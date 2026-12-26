#!/usr/bin/env python3
"""Stdio MCP server and MCP App host for the Brightspace Study Sources panel."""

from __future__ import annotations

import argparse
import copy
import hmac
import ipaddress
import json
import os
import re
import secrets
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, BinaryIO
from urllib.parse import urlparse

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from course_sync import (  # noqa: E402
    MAX_CUSTOM_INSTRUCTIONS_CHARS,
    NOTEBOOKLM_ALLOWED_EXTENSIONS,
    NOTEBOOKLM_FORBIDDEN_PATHS,
    STRICTNESS_LEVELS,
    VALID_LENGTH_MODES,
    _is_excluded_assessment,
    build_clean_filename,
    build_custom_instructions,
    build_custom_instructions_bundle,
    classify_material,
    compute_lock_status,
    compute_sha256_file,
    is_discovery_quarantined,
    is_item_nlm_supported,
    is_primary_local_path,
    load_course_state,
    load_user_profile,
    migrate_strictness_config,
    parse_gdrive_ls_output,
    probe_local_bridge,
    resolve_source_group,
    sanitize_windows_segment,
    save_json_atomic,
    save_user_profile,
    set_strictness_level,
    sniff_document_title,
    utc_now_iso,
    validate_downloaded_file,
    write_custom_instructions_file,
)
from workspace_detect import (  # noqa: E402
    detect_companion_plugins,
    detect_workspace_scope,
)
try:
    from gemini_refine import (  # noqa: E402
        VALID_SESSION_MODES,
        default_gemini_state,
        list_refinement_history,
        load_gemini_state,
        normalize_bare_triggers,
        save_gemini_state,
    )
    _HAS_GEMINI_REFINE = True
except ImportError:
    _HAS_GEMINI_REFINE = False
    VALID_SESSION_MODES = {"continue", "new"}

    def default_gemini_state(ponytail_installed: bool | None = None) -> dict[str, Any]:
        return {"status": "idle", "session_mode": "continue", "thread_url": "", "default_triggers": [], "last_prompt": "", "status_message": ""}

    def list_refinement_history(target_dir: Path, limit: int = 5) -> list[dict[str, Any]]:
        return []

    def load_gemini_state(target_dir: Path, ponytail_installed: bool | None = None) -> dict[str, Any]:
        return default_gemini_state(ponytail_installed=ponytail_installed)

    def normalize_bare_triggers(triggers: list[str]) -> list[str]:
        return list(triggers)

    def save_gemini_state(target_dir: Path, updates: dict[str, Any]) -> dict[str, Any]:
        return updates

try:
    import style_linter  # noqa: E402
except ImportError:
    style_linter = None  # type: ignore[assignment]
import extension_registry  # noqa: E402
import ui_style  # noqa: E402

APP_RESOURCE_URI = "ui://brightspace-study-sync/panel.html"
PANEL_HTML_PATH = SCRIPTS_DIR.parent / "ui" / "dist" / "panel.html"
VALID_LOCK_MODES = {"strict_notebooklm", "local_and_notebooklm", "local_only"}
def _load_plugin_version(default: str = "0.8.1") -> str:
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
_COURSE_INIT_LOCK = threading.Lock()
_COURSE_IMPORT_LOCKS: dict[str, threading.Lock] = {}
_ACTIVE_HTTP_PORT = 9495
_DRIVE_SYNC_STATUS: dict[str, dict[str, Any]] = {}

_CHROME_EXT_ORIGIN_RE = re.compile(r"^chrome-extension://[a-p]{32}$")
MAX_EXTENSION_JSON_BYTES = 64 * 1024
ALLOWED_EXTENSION_IMPORT_EXTS = {
    ".pdf",
    ".pptx",
    ".ppt",
    ".docx",
    ".doc",
    ".xlsx",
    ".xls",
    ".csv",
    ".txt",
    ".md",
    ".html",
    ".htm",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".rtf",
    ".odt",
}


def _get_course_import_lock(course_dir: Path) -> threading.Lock:
    key = str(Path(course_dir).expanduser().resolve()).lower()
    with _STATE_IO_LOCK:
        lock = _COURSE_IMPORT_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _COURSE_IMPORT_LOCKS[key] = lock
        return lock


def _extension_token_path() -> Path:
    override = os.environ.get("BSS_EXTENSION_TOKEN_PATH", "").strip()
    if override:
        return Path(override).expanduser()
    return Path.home() / ".brightspace-study-sync" / "extension_token.json"


def _load_or_create_extension_token() -> str:
    token_path = _extension_token_path()
    with _STATE_IO_LOCK:
        if token_path.is_file():
            try:
                data = json.loads(token_path.read_text(encoding="utf-8"))
                existing = str(data.get("token") or "").strip() if isinstance(data, dict) else ""
                if len(existing) >= 16:
                    return existing
            except (OSError, json.JSONDecodeError):
                pass
        new_token = secrets.token_urlsafe(32)
        token_path.parent.mkdir(parents=True, exist_ok=True)
        save_json_atomic(
            token_path,
            {"token": new_token, "created_at": utc_now_iso()},
        )
        try:
            os.chmod(token_path, 0o600)
        except OSError:
            pass
        return new_token


def _extension_bridge_meta(port: int | None = None) -> dict[str, Any]:
    token = _load_or_create_extension_token()
    hint = f"...{token[-6:]}" if len(token) >= 6 else "***"
    effective_port = int(port) if port is not None else int(_ACTIVE_HTTP_PORT)
    return {
        "paired_token_hint": hint,
        "port": effective_port,
        "token_path": str(_extension_token_path()),
    }


_EXT_BLOCKED_PATH_RE = re.compile(
    r"(?i)(?:/d2l/lms/quizzing/|/d2l/lms/survey/|/d2l/lms/dropbox/|[?&]type=(?:quiz|survey|exam)\b)"
)
_EXT_BLOCKED_DOMAINS = (
    "gradescope.com",
    "crowdmark.com",
    "mobius.cloud",
    "digitaled.com",
    "webwork",
    "pearson.com",
    "mheducation.com",
    "wiley.com",
)
_EXT_ASSESSMENT_KW_RE = re.compile(
    r"(?i)\b(?:quiz|quizzes|midterm|final\s+exam|exam|survey|graded\s+lti|assessment|submission\s+box|dropbox)\b"
)
_EXT_LECTURE_MEDIA_RE = re.compile(
    r"(?i)\b(?:kaltura|mediaspace|panopto|echo360|lecture\s+recording|video)\b"
)


def _is_excluded_extension_download(
    source_url: str,
    filename: str = "",
    module_title: str = "",
    topic_title: str = "",
) -> bool:
    """Enforce client/server parity for excluded assessments and graded LTI links."""
    raw_url = str(source_url or "").strip()
    low_url = raw_url.lower()
    combined_title = " | ".join(part for part in (filename, module_title, topic_title) if part)
    if _is_excluded_assessment("", raw_url, title=combined_title):
        return True
    if _EXT_BLOCKED_PATH_RE.search(raw_url):
        return True
    if any(dom in low_url for dom in _EXT_BLOCKED_DOMAINS):
        return True
    if "/lti/" in low_url and not _EXT_LECTURE_MEDIA_RE.search(f"{low_url} {combined_title}"):
        return True
    if _EXT_ASSESSMENT_KW_RE.search(combined_title) and ("/d2l/lms/" in low_url or "/lti/" in low_url):
        return True
    return False

_EXT_HTML_WRAPPER_URL_RE = re.compile(
    r"(?i)(?:/d2l/home(?:/\d+)?/?(?:[?#]|$)|/d2l/le/(?:content|lessons)/\d+(?:/Home|/downloads/toc)?/?(?:[?#]|$)|/d2l/lp/auth/login|/d2l/error)"
)
_EXT_HOME_HTML_NAME_RE = re.compile(r"(?i)^home(?:\s*\(\d+\))?\.html?$")
_EXT_CONTENT_FILE_URL_RE = re.compile(
    r"(?i)(?:/content/enforced/|/viewContent/|/d2l/api/le/|/content/topics/)"
)


def _is_brightspace_html_wrapper(source_url: str, filename: str) -> bool:
    """Reject Brightspace homepage or viewer HTML wrapper downloads instead of course files."""
    name = Path(filename).name
    if Path(name).suffix.lower() not in {".htm", ".html"}:
        return False
    raw_url = str(source_url or "").strip()
    if _EXT_HTML_WRAPPER_URL_RE.search(raw_url):
        return True
    if _EXT_HOME_HTML_NAME_RE.match(name) and not _EXT_CONTENT_FILE_URL_RE.search(raw_url):
        return True
    return False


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
                "drive_folder_id": {"type": "string"},
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_import_brightspace_zip",
        "description": "Import a Brightspace Table of Contents ZIP locally into a new or existing course workspace.",
        "inputSchema": {
            "type": "object",
            "required": ["zip_path"],
            "properties": {
                "zip_path": {"type": "string"},
                "courses_root": {"type": "string"},
                "course_code": {"type": "string"},
                "target_folder": {"type": "string"},
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_compile_verify",
        "description": "Compile and verify a .md, .tex, or .xlsx study file locally using compile_study_guide.py.",
        "inputSchema": {
            "type": "object",
            "required": ["file_path"],
            "properties": {
                "file_path": {"type": "string"},
                "course_dir": {"type": "string"},
                "threshold": {"type": "number"},
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_anki_push",
        "description": "Push course flashcards to Anki via AnkiConnect.",
        "inputSchema": {
            "type": "object",
            "required": ["course_dir"],
            "properties": {
                "course_dir": {"type": "string"},
                "cards_path": {"type": "string"},
                "deck": {"type": "string"},
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_save_appearance",
        "description": "Persist personal Study Panel appearance and workspace module settings to style.json.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "accentHex": {"type": "string"},
                "gradientPreset": {"type": "string"},
                "showMascotBadge": {"type": "boolean"},
                "workspaceModules": {
                    "type": "object",
                    "properties": {
                        "order": {"type": "array", "items": {"type": "string"}},
                        "hidden": {"type": "array", "items": {"type": "string"}},
                    },
                },
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_create_course_folder",
        "description": "Create a top-level course library folder under courses_root.",
        "inputSchema": {
            "type": "object",
            "required": ["folder_name"],
            "properties": {
                "folder_name": {"type": "string"},
                "courses_root": {"type": "string"},
                "course_dir": {"type": "string"},
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_move_course_folder",
        "description": "Move a course workspace inside courses_root into a folder or back to root.",
        "inputSchema": {
            "type": "object",
            "required": ["course_dir"],
            "properties": {
                "course_dir": {"type": "string"},
                "target_folder": {"type": "string"},
                "courses_root": {"type": "string"},
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_list_extensions",
        "description": "List discovered bundled and community BSS extensions and their enabled state.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "course_dir": {"type": "string"},
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_toggle_extension",
        "description": "Enable or disable a BSS extension globally or for a single course.",
        "inputSchema": {
            "type": "object",
            "required": ["ext_id", "enabled"],
            "properties": {
                "ext_id": {"type": "string"},
                "enabled": {"type": "boolean"},
                "course_dir": {"type": "string"},
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_get_extension_pair_code",
        "description": "Return the persistent Chrome Extension Bridge pairing token for Settings 1-click Copy.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "copy_to_clipboard": {"type": "boolean"},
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
    return Path.home() / "Downloads"


def _resolve_effective_courses_root(courses_root: str | None = None) -> Path:
    for candidate in (courses_root, os.environ.get("BRIGHTSPACE_COURSES_ROOT")):
        if isinstance(candidate, str):
            trimmed = candidate.strip()
            if trimmed and "${" not in trimmed:
                return Path(trimmed).expanduser()
    profile_root = str(load_user_profile().get("courses_root") or "").strip()
    if profile_root and "${" not in profile_root:
        cand_root = Path(profile_root).expanduser()
        if cand_root.is_dir():
            return cand_root
    return Path.home() / "Downloads"


def _is_explicit_courses_root(courses_root: str | None = None) -> bool:
    for candidate in (courses_root, os.environ.get("BRIGHTSPACE_COURSES_ROOT")):
        if isinstance(candidate, str):
            trimmed = candidate.strip()
            if trimmed and "${" not in trimmed:
                return True
    profile_root = str(load_user_profile().get("courses_root") or "").strip()
    if profile_root and "${" not in profile_root:
        cand_root = Path(profile_root).expanduser()
        if cand_root.is_dir():
            return True
    return False


_IGNORED_FOLDER_NAMES = {"node_modules", "__pycache__", ".git", ".sync_staging"}
_SEMESTER_FOLDER_RE = re.compile(
    r"(?:^|[^a-z])(?:winter|summer|fall|spring|term|semester|courses?|brightspace)(?:$|[^a-z])"
    r"|(?:^|[^0-9])20\d{2}[159](?:$|[^0-9])",
    re.IGNORECASE,
)


def _validate_folder_name(raw: str) -> str:
    """Validate a single-segment course library folder name against path traversal."""
    cleaned = str(raw or "").strip()
    if not cleaned or len(cleaned) > 64:
        raise ValueError("Folder name must be 1 to 64 characters.")
    if cleaned in {".", ".."} or cleaned.startswith(".") or cleaned in _IGNORED_FOLDER_NAMES:
        raise ValueError(f"Invalid folder name: {cleaned!r}")
    if any(sep in cleaned for sep in ("/", "\\", ":", "\x00")) or _CONTROL_CHARS_RE.search(cleaned):
        raise ValueError("Folder name cannot contain path separators or control characters.")
    return cleaned


def _can_enable_item(item: dict[str, Any]) -> tuple[bool, str]:
    return is_item_nlm_supported(item)


def _persist_last_course_dir(course_path: Path) -> None:
    try:
        with _STATE_IO_LOCK:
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


def _read_course_summary(
    course_path: Path,
    folder: str = "",
    in_courses_root: bool = True,
) -> dict[str, Any]:
    summary: dict[str, Any] = {
        "course_dir": str(course_path),
        "course_code": course_path.name,
        "course_title": "",
        "folder": folder,
        "in_courses_root": bool(in_courses_root),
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
) -> list[dict[str, Any]]:
    """Find courses up to 2 levels deep under courses_root and 1 level deep under extra roots."""
    found: list[dict[str, Any]] = []
    seen: set[Path] = set()
    try:
        resolved_root = courses_root.resolve()
    except OSError:
        resolved_root = courses_root

    def _add_course(path: Path, folder: str, in_courses_root: bool) -> None:
        try:
            resolved = path.resolve()
        except OSError:
            return
        if resolved not in seen and (path / "course_config.json").is_file():
            seen.add(resolved)
            found.append(_read_course_summary(path, folder=folder, in_courses_root=in_courses_root))

    if courses_root.is_dir():
        try:
            children = sorted(
                (p for p in courses_root.iterdir() if p.is_dir()),
                key=lambda p: p.name.lower(),
            )
        except OSError:
            children = []
        for child in children:
            if (child / "course_config.json").is_file():
                _add_course(child, folder="", in_courses_root=True)
                continue
            if child.name.startswith(".") or child.name in _IGNORED_FOLDER_NAMES:
                continue
            try:
                grandchildren = sorted(
                    (p for p in child.iterdir() if p.is_dir()),
                    key=lambda p: p.name.lower(),
                )
            except OSError:
                continue
            for grandchild in grandchildren:
                _add_course(grandchild, folder=child.name, in_courses_root=True)

    scan_extra = _resolve_extra_roots(courses_root) if extra_roots is None else list(extra_roots)
    for root in scan_extra:
        if not root.is_dir():
            continue
        folder_label = "Projects" if root.name.lower() == "projects" else root.name
        try:
            children = sorted(
                (p for p in root.iterdir() if p.is_dir()),
                key=lambda p: p.name.lower(),
            )
        except OSError:
            continue
        for child in children:
            try:
                in_root = child.resolve().is_relative_to(resolved_root)
            except OSError:
                in_root = False
            _add_course(child, folder=folder_label, in_courses_root=in_root)

    if extra_course_dir is not None and (extra_course_dir / "course_config.json").is_file():
        folder = ""
        in_root = False
        try:
            resolved_extra = extra_course_dir.resolve()
            if resolved_extra.is_relative_to(resolved_root):
                in_root = True
                rel_parts = resolved_extra.relative_to(resolved_root).parts
                if len(rel_parts) >= 2:
                    folder = rel_parts[0]
        except OSError:
            pass
        _add_course(extra_course_dir, folder=folder, in_courses_root=in_root)

    return found


def _has_course_or_semester_marker(
    child: Path,
    courses: list[dict[str, Any]] | None = None,
) -> bool:
    """Return True if a subfolder holds a course or matches a course/semester name marker."""
    child_low = child.name.lower()
    if any(str(c.get("folder") or "").lower() == child_low for c in (courses or [])):
        return True
    if _SEMESTER_FOLDER_RE.search(child.name):
        return True
    try:
        return any(
            (grand / "course_config.json").is_file()
            for grand in child.iterdir()
            if grand.is_dir()
        )
    except OSError:
        return False


def discover_course_folders(
    courses_root: Path,
    courses: list[dict[str, Any]] | None = None,
    explicit_root: bool | None = None,
) -> list[str]:
    """Return top-level non-course subdirectories (including empty folders) plus Projects if present."""
    folders: list[str] = []
    seen_lower: set[str] = set()

    if explicit_root is None:
        try:
            explicit_root = courses_root.resolve() != (Path.home() / "Downloads").resolve()
        except OSError:
            explicit_root = True

    def _push(name: str) -> None:
        key = name.lower()
        if name and key not in seen_lower:
            seen_lower.add(key)
            folders.append(name)

    if courses_root.is_dir():
        try:
            children = sorted(
                (p for p in courses_root.iterdir() if p.is_dir()),
                key=lambda p: p.name.lower(),
            )
        except OSError:
            children = []
        for child in children:
            if child.name.startswith(".") or child.name in _IGNORED_FOLDER_NAMES:
                continue
            if not (child / "course_config.json").is_file():
                if explicit_root or _has_course_or_semester_marker(child, courses):
                    _push(child.name)

    if any(c.get("folder") == "Projects" for c in (courses or [])):
        _push("Projects")

    return sorted(folders, key=lambda s: s.lower())


def _compact_extensions_list(course_dir: Path | None = None) -> list[dict[str, Any]]:
    try:
        exts = extension_registry.discover_extensions(
            repo_root=SCRIPTS_DIR.parent,
            course_dir=course_dir,
        )
    except Exception:
        return []
    return [
        {
            "id": e["id"],
            "name": e["name"],
            "version": e["version"],
            "description": e["description"],
            "category": e["category"],
            "tier": e["tier"],
            "enabled": bool(e["enabled"]),
            "valid": bool(e["valid"]),
            "source_tier": e["source_tier"],
            "panel_cards": e.get("panel_cards") or [],
            "cli_commands": [
                {"name": c.get("name", ""), "description": c.get("description", "")}
                for c in (e.get("cli_commands") or [])
                if isinstance(c, dict)
            ],
            "mcp_tools": [
                {"name": t.get("name", ""), "description": t.get("description", "")}
                for t in (e.get("mcp_tools") or [])
                if isinstance(t, dict)
            ],
        }
        for e in exts
    ]


def _panel_style_payload(resolved_style: dict[str, Any]) -> dict[str, Any]:
    panel_cfg = resolved_style.get("panel") or {}
    payload: dict[str, Any] = {
        "accentHex": panel_cfg.get("accent_hex", "#1A73E8"),
        "gradientPreset": panel_cfg.get("gradient_preset", "solid"),
        "density": resolved_style["density"],
        "showMascotBadge": bool(panel_cfg.get("show_mascot_badge", True)),
        "preset": resolved_style["preset"],
        "stylePath": str(ui_style.get_personal_config_path()),
    }
    if isinstance(panel_cfg.get("workspace_modules"), dict):
        payload["workspaceModules"] = panel_cfg["workspace_modules"]
    return payload


def build_state(
    course_dir: str | None = None,
    courses_root: str | None = None,
    workspace_dir: str | None = None,
    plugins_root: str | None = None,
) -> dict[str, Any]:
    """Load discovered courses, workspace scope, companion status, and course state."""
    root = _resolve_effective_courses_root(courses_root)
    requested = Path(course_dir).expanduser() if course_dir else None
    workspace_course = None
    if requested is None and workspace_dir:
        cand_ws = Path(workspace_dir).expanduser()
        if (cand_ws / "course_config.json").is_file():
            workspace_course = cand_ws
    courses = discover_courses(root, requested or workspace_course)
    course_folders = discover_course_folders(
        root,
        courses,
        explicit_root=_is_explicit_courses_root(courses_root),
    )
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
            "course_folders": course_folders,
            "course_dir": None,
            "config": None,
            "manifest": None,
            "lock_status": None,
            "custom_instructions_length": 0,
            "drive_sync": {"status": "idle", "message": "", "updated_at": None},
            "studio_outputs": [],
            "companions": companions,
            "local_bridge": local_bridge,
            "extension_bridge": _extension_bridge_meta(),
            "workspace_scope": workspace_scope,
            "gemini": gemini_state,
            "gemini_history": gemini_history,
            "style": {
                "preset": resolved_style["preset"],
                "density": resolved_style["density"],
                "panel": _panel_style_payload(resolved_style),
            },
            "extensions": _compact_extensions_list(None),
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

    return {
        "courses_root": str(root),
        "courses": courses,
        "course_folders": course_folders,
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
        "extension_bridge": _extension_bridge_meta(),
        "workspace_scope": workspace_scope,
        "gemini": gemini_state,
        "gemini_history": gemini_history,
        "style": {
            "preset": resolved_style["preset"],
            "density": resolved_style["density"],
            "panel": _panel_style_payload(resolved_style),
        },
        "voice_card": (
            style_linter.voice_card_summary(course_dir=selected)
            if style_linter is not None
            else {"active": False, "scope": "default", "summary": "Style linter extension disabled", "custom_banned_count": 0}
        ),
        "extensions": _compact_extensions_list(selected),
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
        cdir = Path(course_dir).expanduser().resolve()
        local_path = str(args.get("local_path") or "").strip()
        if not local_path or local_path == ".":
            target = cdir
        else:
            target = (cdir / local_path).resolve()
            if not target.is_relative_to(cdir):
                raise ValueError("Path escapes course directory.")
        if not target.exists():
            raise FileNotFoundError(f"Local file not found: {local_path or cdir}")
        open_file = bool(args.get("open_file"))
        if open_file and target.is_file():
            if sys.platform == "win32":
                os.startfile(str(target))
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(target)])
            else:
                subprocess.Popen(["xdg-open", str(target)])
            return _ok_result({"ok": True, "mode": "local", "opened": True, "path": str(target)})
        if sys.platform == "win32":
            cmd = ["explorer.exe", str(target)] if target.is_dir() else ["explorer.exe", f"/select,{target}"]
        elif sys.platform == "darwin":
            cmd = ["open", str(target)] if target.is_dir() else ["open", "-R", str(target)]
        else:
            cmd = ["xdg-open", str(target if target.is_dir() else target.parent)]
        subprocess.Popen(cmd)
        return _ok_result({"ok": True, "mode": "local", "path": str(target)})

    drive_folder_id = str(args.get("drive_folder_id") or "").strip()
    if drive_folder_id:
        if not _DRIVE_FILE_ID_RE.match(drive_folder_id):
            raise ValueError("Invalid drive_folder_id.")
        url = f"https://drive.google.com/drive/folders/{drive_folder_id}"
        webbrowser.open(url, new=2)
        return _ok_result({"ok": True, "mode": "drive", "url": url})

    drive_file_id = str(args.get("drive_file_id") or "").strip()
    if not _DRIVE_FILE_ID_RE.match(drive_file_id):
        raise ValueError("Invalid drive_file_id.")
    url = f"https://drive.google.com/file/d/{drive_file_id}/view"
    webbrowser.open(url, new=2)
    return _ok_result({"ok": True, "mode": "drive", "url": url})


_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
MAX_ZIP_UPLOAD_BYTES = 250 * 1024 * 1024
MAX_COMPILE_UPLOAD_BYTES = 25 * 1024 * 1024
ALLOWED_COMPILE_EXTS = {".md", ".tex", ".xlsx"}


def _sanitize_upload_filename(raw_name: str, allowed_exts: set[str]) -> tuple[str, str]:
    """Return (safe_filename, lower_ext) or raise ValueError on invalid/unsafe names."""
    base = Path(str(raw_name or "").replace("\\", "/")).name.strip()
    if not base or base in {".", ".."}:
        raise ValueError("Missing or invalid upload filename.")
    ext = Path(base).suffix.lower()
    if ext not in allowed_exts:
        raise ValueError(f"Unsupported file extension: {ext or '(none)'}")
    stem = _SAFE_FILENAME_RE.sub("_", Path(base).stem).strip("._-") or "upload"
    return f"{stem[:80]}{ext}", ext


_GENERIC_UPLOAD_STEMS = {"upload", "untitled", "notes", "note", "document", "doc", "draft", "temp", "tmp"}


def _smart_compile_stem(file_path: Path, raw_name: str = "") -> str:
    """Choose a clean output stem from the original upload name or the file's first Markdown heading."""
    candidate = Path(str(raw_name or "").replace("\\", "/")).stem.strip() if raw_name else file_path.stem
    cleaned = _SAFE_FILENAME_RE.sub("_", candidate).strip("._-")
    cleaned = re.sub(r"_+", "_", cleaned)
    if cleaned and not cleaned.lower().startswith("bss_upload_") and cleaned.lower() not in _GENERIC_UPLOAD_STEMS:
        return cleaned[:80]
    try:
        for line in file_path.read_text(encoding="utf-8", errors="ignore").splitlines()[:40]:
            m = re.match(r"^\s*#{1,3}\s+(.+?)\s*#*\s*$", line)
            if m:
                heading_slug = _SAFE_FILENAME_RE.sub("_", m.group(1)).strip("._-")
                heading_slug = re.sub(r"_+", "_", heading_slug)
                if heading_slug:
                    return heading_slug[:80]
    except OSError:
        pass
    return (cleaned[:80] if cleaned and not cleaned.lower().startswith("bss_upload_") else "study_guide")


def _derive_course_code_from_zip(zip_path: Path, explicit_code: str = "") -> str:
    raw = explicit_code.strip() if explicit_code.strip() else zip_path.stem
    raw = re.sub(r"(?i)(?:_?table[_ ]of[_ ]contents|_?toc|_?brightspace)$", "", raw).strip()
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", raw).strip("._-")
    return sanitize_windows_segment((cleaned[:48] or "IMPORTED-COURSE").upper(), fallback="COURSE")


def _tool_app_import_brightspace_zip(args: dict[str, Any]) -> dict[str, Any]:
    zip_raw = str(args.get("zip_path") or "").strip()
    if not zip_raw:
        raise ValueError("zip_path is required.")
    zip_path = Path(zip_raw).expanduser().resolve()
    if not zip_path.is_file() or zip_path.suffix.lower() != ".zip":
        raise ValueError(f"Valid .zip file not found: {zip_path}")

    courses_root = _resolve_effective_courses_root(args.get("courses_root")).resolve()
    courses_root.mkdir(parents=True, exist_ok=True)
    target_folder_raw = str(args.get("target_folder") or "").strip()
    if target_folder_raw:
        folder_name = _validate_folder_name(target_folder_raw)
        dest_root = (courses_root / folder_name).resolve()
        if not dest_root.is_relative_to(courses_root) or dest_root.parent != courses_root:
            raise ValueError("Invalid target_folder path.")
        dest_root.mkdir(parents=True, exist_ok=True)
    else:
        dest_root = courses_root

    course_code = _derive_course_code_from_zip(zip_path, str(args.get("course_code") or ""))
    org_unit_id = str(args.get("org_unit_id") or "").strip()
    course_title = str(args.get("course_title") or "").strip()
    if not target_folder_raw:
        course_dir, course_code = _resolve_or_init_extension_course(
            courses_root,
            org_unit_id=org_unit_id,
            course_code=course_code,
            course_title=course_title,
            fallback_name=zip_path.name,
        )
    else:
        course_code = sanitize_windows_segment(course_code, fallback="COURSE")
        course_dir = (dest_root / course_code).resolve()
        if not course_dir.is_relative_to(courses_root):
            raise ValueError("Invalid course_code path.")

    course_sync_py = SCRIPTS_DIR / "course_sync.py"
    with _get_course_import_lock(course_dir):
        if not (course_dir / "course_config.json").is_file():
            _run_course_sync_init(course_dir.parent, course_code, course_title, org_unit_id)
        if org_unit_id:
            with _STATE_IO_LOCK:
                cfg, _ = load_course_state(course_dir)
                if str(cfg.get("org_unit_id") or "").strip() != org_unit_id:
                    cfg["org_unit_id"] = org_unit_id
                    save_json_atomic(course_dir / "course_config.json", cfg)

        staging_root = course_dir / ".sync_staging"
        staging_root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="toc_unzipped_", dir=str(staging_root)) as tmp_extract:
            sync_proc = subprocess.run(
                [
                    sys.executable,
                    str(course_sync_py),
                    "sync",
                    "--course-dir",
                    str(course_dir),
                    "--toc-zip-handoff",
                    str(zip_path),
                    "--extract-dir",
                    tmp_extract,
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if sync_proc.returncode != 0:
                err_msg = sync_proc.stderr.strip() or sync_proc.stdout.strip() or "course_sync sync failed"
                if any(
                    marker in err_msg
                    for marker in (
                        "BadZipFile",
                        "File is not a zip file",
                        "Unsafe zip",
                        "escapes extract_dir",
                        "not a valid zip",
                        "Bad CRC",
                    )
                ):
                    raise ValueError(f"Invalid or unsafe ZIP archive: {err_msg}")
                raise RuntimeError(err_msg)

            try:
                sync_summary = json.loads(sync_proc.stdout)
            except ValueError:
                sync_summary = {"raw_output": sync_proc.stdout.strip()}

            extract_dir = Path(sync_summary.get("extract_dir") or tmp_extract)
            toc_candidates = [p for p in extract_dir.rglob("toc.json")] if extract_dir.is_dir() else []
            if toc_candidates:
                ingest_proc = subprocess.run(
                    [
                        sys.executable,
                        str(course_sync_py),
                        "ingest",
                        "--course-dir",
                        str(course_dir),
                        "--toc",
                        str(toc_candidates[0]),
                        "--downloads-dir",
                        str(extract_dir),
                    ],
                    capture_output=True,
                    text=True,
                    timeout=120,
                )
                if ingest_proc.returncode != 0:
                    raise RuntimeError(
                        ingest_proc.stderr.strip()
                        or ingest_proc.stdout.strip()
                        or "course_sync ingest failed"
                    )
            elif extract_dir.is_dir():
                ingest_proc = subprocess.run(
                    [
                        sys.executable,
                        str(course_sync_py),
                        "ingest",
                        "--course-dir",
                        str(course_dir),
                        "--from-dir",
                        str(extract_dir),
                    ],
                    capture_output=True,
                    text=True,
                    timeout=120,
                )
                if ingest_proc.returncode != 0:
                    raise RuntimeError(
                        ingest_proc.stderr.strip()
                        or ingest_proc.stdout.strip()
                        or "course_sync ingest failed"
                    )

    _persist_last_course_dir(course_dir)
    state = build_state(str(course_dir), str(courses_root))
    state["import_summary"] = {
        "course_code": course_code,
        "course_dir": str(course_dir),
        "extracted_count": sync_summary.get("extracted_count", 0),
        "oversized_files": sync_summary.get("oversized_files", []),
    }
    return _ok_result(state)


def _allowed_downloads_roots() -> list[Path]:
    roots: list[Path] = [Path.home() / "Downloads"]
    for env_key in ("BSS_DOWNLOADS_DIR", "BRIGHTSPACE_DOWNLOADS_DIR"):
        raw = os.environ.get(env_key, "").strip()
        if raw:
            roots.append(Path(raw).expanduser())
    profile = load_user_profile()
    prof_dl = str(profile.get("downloads_dir") or "").strip() if isinstance(profile, dict) else ""
    if prof_dl:
        roots.append(Path(prof_dl).expanduser())
    legacy_prof = Path.home() / ".brightspace-study-sync" / "user_profile.json"
    if legacy_prof.is_file():
        try:
            ldata = json.loads(legacy_prof.read_text(encoding="utf-8"))
            ldl = str(ldata.get("downloads_dir") or "").strip() if isinstance(ldata, dict) else ""
            if ldl:
                roots.append(Path(ldl).expanduser())
        except (OSError, json.JSONDecodeError):
            pass
    resolved_roots: list[Path] = []
    seen: set[str] = set()
    for r in roots:
        rr = r.resolve(strict=False)
        key = str(rr).lower()
        if key not in seen:
            seen.add(key)
            resolved_roots.append(rr)
    return resolved_roots


def _validate_download_file_path(file_raw: str) -> Path:
    raw = str(file_raw or "").strip()
    if not raw or "\x00" in raw:
        raise ValueError("file_path is required.")
    candidate = Path(raw).expanduser()
    if not candidate.is_absolute():
        raise PermissionError("file_path must be an absolute path inside Downloads.")
    if ".." in candidate.parts:
        raise PermissionError("file_path must not contain '..' traversal segments.")
    # Reject NTFS alternate data streams (any colon outside a leading drive prefix).
    tail = raw[2:] if re.match(r"^[A-Za-z]:[\\/]", raw) else raw
    if ":" in tail:
        raise PermissionError("file_path contains forbidden stream separator.")
    resolved = candidate.resolve(strict=False)
    allowed_roots = _allowed_downloads_roots()
    if not any(resolved.is_relative_to(root) for root in allowed_roots):
        raise PermissionError(
            f"file_path '{resolved}' is outside allowed Downloads directories."
        )
    if candidate.is_symlink() or not resolved.exists():
        raise FileNotFoundError(f"Downloaded file not found: {resolved}")
    if not stat.S_ISREG(resolved.lstat().st_mode):
        raise PermissionError(f"file_path is not a regular file: {resolved}")
    return resolved


def _normalize_course_match_key(value: str) -> str:
    return re.sub(r"[\s_-]+", "", str(value or "")).upper()


def _find_matching_course_folder(courses_root: Path, clean_code: str) -> Path | None:
    """Find an existing 1-level or 2-level folder under courses_root matching clean_code."""
    target_key = _normalize_course_match_key(clean_code)
    if not target_key or not courses_root.is_dir():
        return None
    resolved_root = courses_root.resolve()
    try:
        children = sorted(
            (p for p in courses_root.iterdir() if p.is_dir()),
            key=lambda p: p.name.lower(),
        )
    except OSError:
        return None
    two_level_matches: list[Path] = []
    for child in children:
        if child.name.startswith(".") or child.name in _IGNORED_FOLDER_NAMES:
            continue
        try:
            resolved_child = child.resolve()
        except OSError:
            continue
        if not resolved_child.is_relative_to(resolved_root):
            continue
        if _normalize_course_match_key(child.name) == target_key:
            return resolved_child
        try:
            grandchildren = sorted(
                (p for p in child.iterdir() if p.is_dir()),
                key=lambda p: p.name.lower(),
            )
        except OSError:
            continue
        for grandchild in grandchildren:
            if grandchild.name.startswith(".") or grandchild.name in _IGNORED_FOLDER_NAMES:
                continue
            try:
                resolved_gc = grandchild.resolve()
            except OSError:
                continue
            if not resolved_gc.is_relative_to(resolved_root):
                continue
            if _normalize_course_match_key(grandchild.name) == target_key:
                two_level_matches.append(resolved_gc)
    return two_level_matches[0] if two_level_matches else None


def _run_course_sync_init(
    init_root: Path,
    init_course: str,
    course_title: str,
    org_unit_id: str = "",
) -> None:
    course_sync_py = SCRIPTS_DIR / "course_sync.py"
    init_cmd = [
        sys.executable,
        str(course_sync_py),
        "init",
        "--course",
        init_course,
        "--root",
        str(init_root),
    ]
    if course_title:
        init_cmd.extend(["--title", course_title[:120]])
    if org_unit_id:
        init_cmd.extend(["--org-unit-id", org_unit_id])
    init_proc = subprocess.run(init_cmd, capture_output=True, text=True, timeout=60)
    if init_proc.returncode != 0:
        raise RuntimeError(init_proc.stderr.strip() or init_proc.stdout.strip() or "course_sync init failed")


def _resolve_or_init_extension_course(
    courses_root: Path,
    org_unit_id: str,
    course_code: str,
    course_title: str,
    fallback_name: str,
) -> tuple[Path, str]:
    with _COURSE_INIT_LOCK:
        courses_root.mkdir(parents=True, exist_ok=True)
        existing = discover_courses(courses_root)
        clean_ou = str(org_unit_id or "").strip()
        raw_code = re.sub(r"[^A-Za-z0-9._-]+", "-", str(course_code or "").strip()).strip("._-").upper()
        clean_code = sanitize_windows_segment(raw_code, fallback="COURSE") if raw_code else ""
        norm_code = _normalize_course_match_key(clean_code)

        # 1. Match by org_unit_id in course_config.json
        if clean_ou:
            for entry in existing:
                cdir = Path(entry["course_dir"])
                try:
                    cfg, _ = load_course_state(cdir)
                except (OSError, ValueError, json.JSONDecodeError):
                    continue
                saved_ou = str(cfg.get("org_unit_id") or cfg.get("brightspace_org_unit_id") or "").strip()
                if saved_ou and saved_ou == clean_ou:
                    return cdir.resolve(), str(cfg.get("course_code") or cdir.name)

        # 2. Match by course_code (exact, then normalized)
        if clean_code:
            norm_match: tuple[Path, str] | None = None
            for entry in existing:
                cdir = Path(entry["course_dir"])
                try:
                    cfg, _ = load_course_state(cdir)
                except (OSError, ValueError, json.JSONDecodeError):
                    continue
                saved_code = str(cfg.get("course_code") or cdir.name).strip().upper()
                if saved_code == clean_code:
                    return cdir.resolve(), str(cfg.get("course_code") or clean_code)
                if norm_match is None and _normalize_course_match_key(saved_code) == norm_code:
                    norm_match = (cdir.resolve(), str(cfg.get("course_code") or clean_code))
            if norm_match is not None:
                return norm_match

        # 3. Match existing 1-level or 2-level folder (e.g. Fall 2026/ENG2040) before creating a root duplicate
        matched_dir = _find_matching_course_folder(courses_root, clean_code) if clean_code else None
        if matched_dir is not None:
            if not (matched_dir / "course_config.json").is_file():
                sanitized_name = sanitize_windows_segment(matched_dir.name, fallback=clean_code or "COURSE")
                if sanitized_name == matched_dir.name:
                    _run_course_sync_init(matched_dir.parent, matched_dir.name, course_title, clean_ou)
                else:
                    # Preserve existing folder name (e.g. spaces like "CVG 5175") without leaving a sibling.
                    with tempfile.TemporaryDirectory() as stage_tmp:
                        stage_root = Path(stage_tmp)
                        _run_course_sync_init(stage_root, clean_code or sanitized_name, course_title, clean_ou)
                        staged_dir = stage_root / sanitize_windows_segment(clean_code or sanitized_name, fallback="COURSE")
                        for item in staged_dir.rglob("*"):
                            rel = item.relative_to(staged_dir)
                            dst = matched_dir / rel
                            if item.is_dir():
                                dst.mkdir(parents=True, exist_ok=True)
                            elif not dst.exists():
                                dst.parent.mkdir(parents=True, exist_ok=True)
                                shutil.copy2(str(item), str(dst))
            try:
                cfg, _ = load_course_state(matched_dir)
                resolved_code = str(cfg.get("course_code") or clean_code or matched_dir.name)
            except (OSError, ValueError, json.JSONDecodeError):
                resolved_code = clean_code or matched_dir.name
            return matched_dir, resolved_code

        # 4. Initialize new course workspace
        raw_derived = clean_code or (f"OU-{clean_ou}" if clean_ou else _derive_course_code_from_zip(Path(fallback_name), ""))
        derived_code = sanitize_windows_segment(raw_derived, fallback="COURSE")
        course_dir = (courses_root / derived_code).resolve()
        if not course_dir.is_relative_to(courses_root.resolve()):
            raise ValueError("Invalid course folder path.")

        if not (course_dir / "course_config.json").is_file():
            _run_course_sync_init(courses_root, derived_code, course_title, clean_ou)

        return course_dir, derived_code


def _tool_app_import_brightspace_file(args: dict[str, Any]) -> dict[str, Any]:
    src_path = _validate_download_file_path(str(args.get("file_path") or ""))
    ext = src_path.suffix.lower()
    if ext not in ALLOWED_EXTENSION_IMPORT_EXTS:
        raise ValueError(f"Unsupported file extension for extension import: {ext or '(none)'}")

    source_url = str(args.get("source_url") or "").strip()
    module_title = str(args.get("module_title") or "").strip()
    topic_title = str(args.get("topic_title") or "").strip()
    org_unit_id = str(args.get("org_unit_id") or "").strip()
    course_code_arg = str(args.get("course_code") or "").strip()
    course_title_arg = str(args.get("course_title") or "").strip()

    if _is_excluded_extension_download(source_url, src_path.name, module_title, topic_title):
        raise PermissionError("Blocked excluded assessment or graded LTI file.")
    if _is_brightspace_html_wrapper(source_url, src_path.name):
        raise ValueError(
            "Rejected Brightspace HTML wrapper page (not a course file). "
            "Open the course -> Content -> Table of Contents -> Download."
        )
    valid_ok, valid_reason = validate_downloaded_file(src_path)
    if not valid_ok:
        raise ValueError(f"Rejected invalid download ({valid_reason}).")

    courses_root = _resolve_effective_courses_root(args.get("courses_root")).resolve()
    course_dir, course_code = _resolve_or_init_extension_course(
        courses_root=courses_root,
        org_unit_id=org_unit_id,
        course_code=course_code_arg,
        course_title=course_title_arg,
        fallback_name=src_path.name,
    )

    with _get_course_import_lock(course_dir):
        sha256 = compute_sha256_file(src_path)
        with _STATE_IO_LOCK:
            cfg, manifest = load_course_state(course_dir)
            if org_unit_id and str(cfg.get("org_unit_id") or "").strip() != org_unit_id:
                cfg["org_unit_id"] = org_unit_id
                save_json_atomic(course_dir / "course_config.json", cfg)

            items = manifest.setdefault("items", {})
            for existing in items.values():
                if isinstance(existing, dict) and str(existing.get("sha256") or "") == sha256:
                    return {
                        "status": "duplicate_skipped",
                        "duplicate_skipped": True,
                        "course_code": course_code,
                        "course_dir": str(course_dir),
                        "filename": src_path.name,
                        "local_path": str(existing.get("local_path") or ""),
                        "category": str(existing.get("category") or ""),
                        "sha256": sha256,
                        "org_unit_id": org_unit_id,
                    }

        doc_title = sniff_document_title(src_path, course_code=course_code, course_title=course_title_arg)
        category = classify_material(module_title, topic_title, doc_title, src_path.name)
        dest_dir = (course_dir / "sources" / category).resolve()
        if not dest_dir.is_relative_to(course_dir.resolve()):
            raise ValueError("Invalid target category directory.")
        dest_dir.mkdir(parents=True, exist_ok=True)

        clean_name = build_clean_filename(category, topic_title, doc_title, src_path.name, module_title)
        dest_path = dest_dir / clean_name
        if dest_path.exists():
            dest_path = dest_dir / f"{dest_path.stem}_{sha256[:8]}{dest_path.suffix}"

        # COPY from Downloads so Chrome's Downloads history stays intact.
        shutil.copy2(str(src_path), str(dest_path))
        rel_posix = dest_path.relative_to(course_dir).as_posix()
        topic_id = f"ext_{sha256[:12]}"

        is_primary = is_primary_local_path(rel_posix) and not is_discovery_quarantined(
            {"category": category, "local_path": rel_posix}
        )
        nlm_supported = is_primary and (dest_path.suffix.lower() in NOTEBOOKLM_ALLOWED_EXTENSIONS)

        with _STATE_IO_LOCK:
            latest_cfg, latest_manifest = load_course_state(course_dir)
            latest_items = latest_manifest.setdefault("items", {})
            latest_items[topic_id] = {
                "topic_id": topic_id,
                "title": doc_title or topic_title or src_path.stem,
                "original_filename": src_path.name,
                "local_path": rel_posix,
                "category": category,
                "sha256": sha256,
                "status": "synced",
                "is_primary_source": is_primary,
                "active_for_query": nlm_supported,
                "source_url": source_url,
                "module_title": module_title,
                "org_unit_id": org_unit_id,
                "imported_at": utc_now_iso(),
                "origin": "chrome_extension_bridge",
            }
            save_json_atomic(course_dir / "manifest.json", latest_manifest)
            if nlm_supported:
                _mark_dirty_if_nlm_enabled(course_dir, latest_cfg)

    _persist_last_course_dir(course_dir)
    return {
        "status": "imported",
        "duplicate_skipped": False,
        "course_code": course_code,
        "course_dir": str(course_dir),
        "filename": dest_path.name,
        "local_path": rel_posix,
        "category": category,
        "sha256": sha256,
        "org_unit_id": org_unit_id,
        "topic_id": topic_id,
    }


def _copy_text_to_os_clipboard(text: str) -> bool:
    """Copy text using the platform clipboard utility (no shell interpolation)."""
    value = str(text or "")
    if not value:
        return False
    kwargs: dict[str, Any] = {
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "timeout": 5,
    }
    try:
        if sys.platform == "win32":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            if value.isascii():
                clip_bin = shutil.which("clip.exe") or shutil.which("clip")
                if not clip_bin:
                    return False
                proc = subprocess.run([clip_bin], input=value.encode("utf-8"), **kwargs)
                return proc.returncode == 0
            ps_bin = shutil.which("powershell.exe") or shutil.which("powershell")
            if not ps_bin:
                return False
            proc = subprocess.run(
                [
                    ps_bin,
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    "[Console]::InputEncoding=[Text.Encoding]::UTF8; Set-Clipboard -Value ([Console]::In.ReadToEnd())",
                ],
                input=value.encode("utf-8"),
                **kwargs,
            )
            return proc.returncode == 0
        if sys.platform == "darwin":
            pbcopy = shutil.which("pbcopy")
            if not pbcopy:
                return False
            proc = subprocess.run([pbcopy], input=value.encode("utf-8"), **kwargs)
            return proc.returncode == 0
        wl_copy = shutil.which("wl-copy")
        if wl_copy:
            proc = subprocess.run([wl_copy], input=value.encode("utf-8"), **kwargs)
            return proc.returncode == 0
        xclip = shutil.which("xclip")
        if xclip:
            proc = subprocess.run([xclip, "-selection", "clipboard"], input=value.encode("utf-8"), **kwargs)
            return proc.returncode == 0
        return False
    except (OSError, subprocess.SubprocessError):
        return False


def _tool_app_get_extension_pair_code(args: dict[str, Any]) -> dict[str, Any]:
    token = _load_or_create_extension_token()
    meta = _extension_bridge_meta()
    copied = False
    if bool((args or {}).get("copy_to_clipboard")):
        copied = _copy_text_to_os_clipboard(token)
    return _ok_result({
        "token": token,
        "paired_token_hint": meta["paired_token_hint"],
        "port": meta["port"],
        "token_path": meta["token_path"],
        "copied": copied,
    })


def _lint_style_or_default(file_path: Path, course_dir: Path | None) -> dict[str, Any]:
    if style_linter is not None:
        return style_linter.lint_file(file_path, course_dir=course_dir)
    return {
        "style_score": 100,
        "style_status": "ok",
        "findings_count": 0,
        "findings": [],
        "voice_card_active": False,
        "voice_card_scope": "default",
        "style_fix_prompt": "",
    }


def _persist_uploaded_compile_file(
    file_path: Path,
    course_dir: Path | None,
    output_name: str,
) -> str | None:
    if not (course_dir and course_dir.is_dir()):
        return None
    persist_dir = course_dir / "notes" / "study-sets"
    persist_dir.mkdir(parents=True, exist_ok=True)
    safe_out, _ = _sanitize_upload_filename(output_name or file_path.name, ALLOWED_COMPILE_EXTS)
    persist_path = persist_dir / safe_out
    shutil.copy2(str(file_path), str(persist_path))
    return str(persist_path)


def _tool_app_compile_verify(args: dict[str, Any]) -> dict[str, Any]:
    file_raw = str(args.get("file_path") or "").strip()
    if not file_raw:
        raise ValueError("file_path is required.")
    file_path = Path(file_raw).expanduser().resolve()
    if not file_path.is_file():
        raise FileNotFoundError(f"File not found: {file_path}")
    ext = file_path.suffix.lower()
    if ext not in ALLOWED_COMPILE_EXTS:
        raise ValueError("Only .md, .tex, or .xlsx files are supported.")

    course_dir_raw = str(args.get("course_dir") or "").strip()
    course_dir = Path(course_dir_raw).expanduser().resolve() if course_dir_raw else None
    ephemeral_upload = bool(args.get("ephemeral_upload", False))
    output_name = str(args.get("output_name") or "").strip()
    threshold_raw = float(args.get("threshold") if args.get("threshold") is not None else 80)
    threshold_ratio = threshold_raw / 100.0 if threshold_raw > 1.0 else threshold_raw
    compile_script = SCRIPTS_DIR / "compile_study_guide.py"

    if ext == ".md":
        if course_dir and course_dir.is_dir():
            out_dir = course_dir / "notes" / "study-sets"
        elif ephemeral_upload:
            out_dir = _resolve_effective_courses_root(args.get("courses_root")) / "_compiled"
        else:
            out_dir = file_path.parent
        out_dir.mkdir(parents=True, exist_ok=True)
        out_stem = _smart_compile_stem(file_path, output_name)
        out_docx = out_dir / f"{out_stem}.docx"
        comp_proc = subprocess.run(
            [sys.executable, str(compile_script), "compile", "--input", str(file_path), "--docx", str(out_docx)],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if comp_proc.returncode != 0:
            raw_err = comp_proc.stderr.strip() or comp_proc.stdout.strip() or "compile failed"
            if "No module named 'docx'" in raw_err or "python-docx is required" in raw_err:
                raise RuntimeError(
                    "Missing dependency: python-docx is required for Markdown-to-DOCX compilation. "
                    f'Install it with: "{sys.executable}" -m pip install python-docx'
                )
            err_lines = [line.strip() for line in raw_err.splitlines() if line.strip()]
            raise RuntimeError(err_lines[-1] if err_lines else "compile failed")

        patch_cmd = [
            sys.executable,
            str(compile_script),
            "pass2-patch",
            "--input",
            str(file_path),
            "--threshold",
            f"{threshold_ratio:.2f}",
        ]
        patch_proc = subprocess.run(patch_cmd, capture_output=True, text=True, timeout=120)
        flagged = 0
        below = 0
        skipped = 0
        if patch_proc.returncode == 0:
            try:
                patch_data = json.loads(patch_proc.stdout)
                flagged = int(patch_data.get("total_flagged_slots", 0))
                below = len(patch_data.get("below_threshold_slots", []))
                skipped = int(patch_data.get("skipped_clean_lines", 0))
            except ValueError:
                pass
        total_lines = max(1, skipped + flagged)
        af3_score = round(((total_lines - below) / total_lines) * 100) if flagged else 100
        style_report = _lint_style_or_default(file_path, course_dir)
        return _ok_result({
            "ok": True,
            "file_type": "md",
            "af3_score": af3_score,
            "below_threshold_count": below,
            "output_path": str(out_docx),
            "status": "verified" if below == 0 else "review_needed",
            "style_score": style_report["style_score"],
            "style_status": style_report["style_status"],
            "style_findings_count": style_report["findings_count"],
            "style_findings": style_report["findings"][:12],
            "voice_card_active": style_report["voice_card_active"],
            "voice_card_scope": style_report["voice_card_scope"],
            "style_fix_prompt": style_report["style_fix_prompt"],
        })

    if ext == ".tex":
        lint_proc = subprocess.run(
            [sys.executable, str(compile_script), "lint", "--input", str(file_path)],
            capture_output=True,
            text=True,
            timeout=60,
        )
        try:
            lint_data = json.loads(lint_proc.stdout)
        except ValueError:
            lint_data = {"compliant": lint_proc.returncode == 0, "violations": []}
        compliant = bool(lint_data.get("compliant", False))
        style_report = _lint_style_or_default(file_path, course_dir)
        output_path_val = (
            _persist_uploaded_compile_file(file_path, course_dir, output_name)
            if ephemeral_upload
            else str(file_path)
        )
        return _ok_result({
            "ok": True,
            "file_type": "tex",
            "af3_score": 100 if compliant else 70,
            "compliant": compliant,
            "violations": lint_data.get("violations", []),
            "output_path": output_path_val,
            "status": "verified" if compliant else "review_needed",
            "style_score": style_report["style_score"],
            "style_status": style_report["style_status"],
            "style_findings_count": style_report["findings_count"],
            "style_findings": style_report["findings"][:12],
            "voice_card_active": style_report["voice_card_active"],
            "voice_card_scope": style_report["voice_card_scope"],
            "style_fix_prompt": style_report["style_fix_prompt"],
        })

    # .xlsx lightweight structural verification
    import zipfile
    if not zipfile.is_zipfile(file_path):
        raise ValueError("Invalid .xlsx workbook archive.")
    output_path_val = (
        _persist_uploaded_compile_file(file_path, course_dir, output_name)
        if ephemeral_upload
        else str(file_path)
    )
    return _ok_result({
        "ok": True,
        "file_type": "xlsx",
        "af3_score": 100,
        "output_path": output_path_val,
        "status": "verified",
    })


def _tool_app_anki_push(args: dict[str, Any]) -> dict[str, Any]:
    course_dir_raw = str(args.get("course_dir") or "").strip()
    if not course_dir_raw:
        raise ValueError("course_dir is required.")
    course_dir = Path(course_dir_raw).expanduser().resolve()
    if not course_dir.is_dir():
        raise FileNotFoundError(f"Course directory not found: {course_dir}")

    try:
        res = extension_registry.invoke_mcp_tool(
            "ext_anki_push",
            args,
            repo_root=SCRIPTS_DIR.parent,
            course_dir=course_dir,
        )
    except LookupError as exc:
        raise ValueError(f"Anki extension is unavailable or disabled: {exc}") from exc
    if isinstance(res, dict) and not res.get("ok", True):
        err_type = res.get("error_type", "")
        err_msg = str(res.get("error") or "Anki push failed.")
        if err_type == "missing_cards":
            raise FileNotFoundError(err_msg)
        raise RuntimeError(err_msg)
    return _ok_result(res if isinstance(res, dict) else {"ok": True, "result": res})


def _tool_app_list_extensions(args: dict[str, Any]) -> dict[str, Any]:
    cdir_raw = str(args.get("course_dir") or "").strip()
    cdir = Path(cdir_raw).expanduser() if cdir_raw else None
    return _ok_result({"ok": True, "extensions": _compact_extensions_list(cdir)})


def _tool_app_toggle_extension(args: dict[str, Any]) -> dict[str, Any]:
    ext_id = str(args.get("ext_id") or "").strip()
    if not ext_id:
        raise ValueError("ext_id is required.")
    enabled = bool(args.get("enabled", False))
    cdir_raw = str(args.get("course_dir") or "").strip() or None
    extension_registry.set_extension_enabled(ext_id, enabled, course_dir=cdir_raw)
    return _ok_result(build_state(course_dir=cdir_raw))


def _tool_app_save_appearance(args: dict[str, Any]) -> dict[str, Any]:
    """Persist personal Study Panel appearance and module settings via ui_style.get_personal_config_path()."""
    style_path = ui_style.get_personal_config_path()
    style_path.parent.mkdir(parents=True, exist_ok=True)
    with _STATE_IO_LOCK:
        existing: dict[str, Any] = {}
        if style_path.is_file():
            try:
                raw = json.loads(style_path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    existing = raw
            except (OSError, ValueError):
                existing = {}
        panel_obj = existing.setdefault("panel", {})
        if not isinstance(panel_obj, dict):
            panel_obj = {}
            existing["panel"] = panel_obj

        if "accentHex" in args and args["accentHex"] is not None:
            accent = str(args["accentHex"]).strip()
            if not re.match(r"^#[0-9A-Fa-f]{6}$", accent):
                raise ValueError("accentHex must be a 6-digit hex color like #1A73E8.")
            panel_obj["accent_hex"] = accent
        if "gradientPreset" in args and args["gradientPreset"] is not None:
            grad = str(args["gradientPreset"]).strip().lower()
            if grad not in {"solid", "subtle-accent", "ocean-mist", "warm-dusk"}:
                grad = "solid"
            panel_obj["gradient_preset"] = grad
        if "showMascotBadge" in args and args["showMascotBadge"] is not None:
            panel_obj["show_mascot_badge"] = bool(args["showMascotBadge"])
        if "workspaceModules" in args and isinstance(args["workspaceModules"], dict):
            wm = args["workspaceModules"]
            order = [str(x).strip() for x in wm.get("order", []) if isinstance(x, str) and x.strip()]
            hidden = [str(x).strip() for x in wm.get("hidden", []) if isinstance(x, str) and x.strip()]
            panel_obj["workspace_modules"] = {"order": order, "hidden": hidden}

        style_path.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")

    return _ok_result({"ok": True, "panel": panel_obj, "style_path": str(style_path)})


def _tool_app_create_course_folder(args: dict[str, Any]) -> dict[str, Any]:
    """Create a top-level folder under courses_root for organizing courses."""
    folder_name = _validate_folder_name(args.get("folder_name") or "")
    root = _resolve_effective_courses_root(args.get("courses_root")).resolve()
    root.mkdir(parents=True, exist_ok=True)
    target = (root / folder_name).resolve()
    if not target.is_relative_to(root) or target.parent != root:
        raise ValueError("Invalid folder path.")
    target.mkdir(parents=True, exist_ok=True)
    cdir = str(args.get("course_dir") or "").strip() or None
    return _ok_result(build_state(course_dir=cdir, courses_root=str(root)))


def _tool_app_move_course_folder(args: dict[str, Any]) -> dict[str, Any]:
    """Move a course inside courses_root into a folder or back to root (empty target_folder)."""
    course_raw = str(args.get("course_dir") or "").strip()
    if not course_raw:
        raise ValueError("course_dir is required.")
    root = _resolve_effective_courses_root(args.get("courses_root")).resolve()
    src = Path(course_raw).expanduser().resolve()
    if not src.is_relative_to(root) or src == root:
        raise ValueError("Only courses inside courses_root can be moved.")
    if not (src / "course_config.json").is_file():
        raise FileNotFoundError(f"course_config.json not found in {src}")

    target_raw = str(args.get("target_folder") or "").strip()
    if target_raw:
        folder_name = _validate_folder_name(target_raw)
        dest_parent = (root / folder_name).resolve()
        if not dest_parent.is_relative_to(root) or dest_parent.parent != root:
            raise ValueError("Invalid target_folder path.")
        dest_parent.mkdir(parents=True, exist_ok=True)
    else:
        dest_parent = root

    dst = (dest_parent / src.name).resolve()
    if not dst.is_relative_to(root):
        raise ValueError("Invalid destination path.")
    if dst == src:
        return _ok_result(build_state(course_dir=str(src), courses_root=str(root)))
    if dst.exists():
        raise ValueError(f"Destination already exists: {dst}")

    with _STATE_IO_LOCK:
        shutil.move(str(src), str(dst))
    _persist_last_course_dir(dst)
    return _ok_result(build_state(course_dir=str(dst), courses_root=str(root)))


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
    "app_import_brightspace_zip": _tool_app_import_brightspace_zip,
    "app_compile_verify": _tool_app_compile_verify,
    "app_anki_push": _tool_app_anki_push,
    "app_save_appearance": _tool_app_save_appearance,
    "app_create_course_folder": _tool_app_create_course_folder,
    "app_move_course_folder": _tool_app_move_course_folder,
    "app_list_extensions": _tool_app_list_extensions,
    "app_toggle_extension": _tool_app_toggle_extension,
    "app_get_extension_pair_code": _tool_app_get_extension_pair_code,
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
        ext_tools = [
            {
                "name": t["name"],
                "description": t.get("description", ""),
                "inputSchema": t.get("inputSchema") or {"type": "object"},
                "_meta": {"ui": {"visibility": ["app"]}},
            }
            for t in extension_registry.get_enabled_mcp_tools(repo_root=SCRIPTS_DIR.parent)
            if t.get("name") and t["name"] not in TOOL_HANDLERS
        ]
        return _jsonrpc_result(req_id, {"tools": [*TOOL_DEFINITIONS, *ext_tools]})

    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        if not isinstance(args, dict):
            return _jsonrpc_error(req_id, -32602, "Tool arguments must be an object.")
        handler = TOOL_HANDLERS.get(name)
        if handler is None:
            try:
                ext_res = extension_registry.invoke_mcp_tool(
                    str(name or ""),
                    args,
                    repo_root=SCRIPTS_DIR.parent,
                    course_dir=args.get("course_dir") or None,
                )
                return _jsonrpc_result(req_id, _ok_result(ext_res if isinstance(ext_res, dict) else {"ok": True, "result": ext_res}))
            except LookupError:
                return _jsonrpc_error(req_id, -32602, f"Unknown tool: {name}")
            except (ValueError, FileNotFoundError, OSError, RuntimeError) as exc:
                return _jsonrpc_result(
                    req_id,
                    {
                        "content": [{"type": "text", "text": str(exc)}],
                        "structuredContent": {"error": str(exc)},
                        "isError": True,
                    },
                )
        try:
            res = handler(args)
            return _jsonrpc_result(req_id, res)
        except (ValueError, FileNotFoundError, OSError, RuntimeError) as exc:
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


def is_loopback_host(host: str) -> bool:
    """Return True only for loopback hostnames or loopback IP addresses."""
    cleaned = str(host or "").strip().lower().strip("[]")
    if cleaned == "localhost":
        return True
    try:
        return ipaddress.ip_address(cleaned).is_loopback
    except ValueError:
        return False


def _inject_session_token(html_text: str, token: str) -> str:
    """Inject per-boot session token meta tag into GET / HTML without touching disk."""
    meta_tag = f'<meta name="bss-session-token" content="{token}">'
    if "</head>" in html_text:
        return html_text.replace("</head>", f"  {meta_tag}\n</head>", 1)
    return meta_tag + "\n" + html_text


def _is_valid_loopback_host_header(host_header: str, expected_port: int) -> bool:
    raw = str(host_header or "").strip().lower()
    if not raw:
        return False
    if raw.startswith("["):
        if "]" not in raw:
            return False
        host_part, rest = raw[1:].split("]", 1)
        port_part = rest[1:] if rest.startswith(":") else ""
    elif ":" in raw:
        host_part, port_part = raw.rsplit(":", 1)
    else:
        host_part, port_part = raw, ""
    if not is_loopback_host(host_part):
        return False
    if port_part and port_part != str(expected_port):
        return False
    return True


def _is_valid_loopback_origin(origin_header: str) -> bool:
    if not origin_header:
        return True
    parsed = urlparse(origin_header)
    if parsed.scheme not in {"http", "https"}:
        return False
    return is_loopback_host(parsed.hostname or "")


class StudyPanelHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address: tuple[str, int], session_token: str, port: int) -> None:
        self.session_token = session_token
        self.bound_port = port
        super().__init__(server_address, StudyPanelHTTPHandler)


class StudyPanelHTTPHandler(BaseHTTPRequestHandler):
    server: StudyPanelHTTPServer

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_json(self, status: int, payload: dict[str, Any], cors_origin: str = "") -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if cors_origin:
            self.send_header("Access-Control-Allow-Origin", cors_origin)
            self.send_header("Vary", "Origin")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _reject_proxy_or_bad_host(self) -> bool:
        if (
            self.headers.get("X-Forwarded-For")
            or self.headers.get("Forwarded")
            or self.headers.get("X-Real-IP")
        ):
            self._send_json(403, {"error": "Proxy headers are forbidden on loopback server."})
            return True
        if not _is_valid_loopback_host_header(self.headers.get("Host", ""), self.server.bound_port):
            self._send_json(403, {"error": "Invalid Host header."})
            return True
        return False

    def _reject_extension_if_unsafe(self, require_token: bool = True) -> tuple[bool, str]:
        if self._reject_proxy_or_bad_host():
            return True, ""
        origin = (self.headers.get("Origin") or "").strip()
        cors_origin = ""
        if origin:
            if not _CHROME_EXT_ORIGIN_RE.fullmatch(origin):
                self._send_json(403, {"error": "Forbidden Origin for extension endpoint."})
                return True, ""
            cors_origin = origin
        if require_token:
            token = (self.headers.get("X-BSS-Extension-Token") or "").strip()
            expected = _load_or_create_extension_token()
            if not token or not hmac.compare_digest(token, expected):
                self._send_json(403, {"error": "Missing or invalid X-BSS-Extension-Token."}, cors_origin=cors_origin)
                return True, cors_origin
        return False, cors_origin

    def do_OPTIONS(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if not path.startswith("/api/extension/"):
            self._send_json(404, {"error": f"Not found: {path}"})
            return
        if self._reject_proxy_or_bad_host():
            return
        origin = (self.headers.get("Origin") or "").strip()
        if not origin or not _CHROME_EXT_ORIGIN_RE.fullmatch(origin):
            self._send_json(403, {"error": "Forbidden CORS preflight Origin."})
            return
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-BSS-Extension-Token")
        self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Vary", "Origin")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _reject_if_unsafe(self, require_token: bool = False) -> bool:
        if self._reject_proxy_or_bad_host():
            return True
        origin = self.headers.get("Origin", "")
        if origin and not _is_valid_loopback_origin(origin):
            self._send_json(403, {"error": "Invalid Origin header."})
            return True
        if require_token:
            token = self.headers.get("X-BSS-Token", "")
            if not token or not hmac.compare_digest(token, self.server.session_token):
                self._send_json(403, {"error": "Missing or invalid X-BSS-Token."})
                return True
        return False

    def do_HEAD(self) -> None:  # noqa: N802
        self._serve_get(send_body=False)

    def do_GET(self) -> None:  # noqa: N802
        self._serve_get(send_body=True)

    def _serve_get(self, send_body: bool = True) -> None:
        path = urlparse(self.path).path
        if path == "/api/extension/status":
            rejected, cors_origin = self._reject_extension_if_unsafe(require_token=True)
            if rejected:
                return
            self._send_json(
                200,
                {
                    "ok": True,
                    "paired": True,
                    "version": _load_plugin_version(),
                    "port": self.server.bound_port,
                },
                cors_origin=cors_origin,
            )
            return
        if self._reject_if_unsafe(require_token=False):
            return
        if path == "/api/health":
            self._send_json(
                200,
                {
                    "ok": True,
                    "mode": "standalone",
                    "version": _load_plugin_version(),
                    "port": self.server.bound_port,
                },
            )
            return
        if path in {"/", "/index.html"}:
            try:
                html_text = _inject_session_token(read_panel_html(), self.server.session_token)
            except OSError as exc:
                self._send_json(500, {"error": str(exc)})
                return
            body = html_text.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if send_body:
                self.wfile.write(body)
            return
        self._send_json(404, {"error": f"Not found: {path}"})

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/api/extension/import":
            self._handle_api_extension_import()
            return
        if self._reject_if_unsafe(require_token=True):
            return
        if path == "/api/tool":
            self._handle_api_tool()
            return
        if path == "/api/upload":
            self._handle_api_upload()
            return
        self._send_json(404, {"error": f"Not found: {path}"})

    def _handle_api_extension_import(self) -> None:
        rejected, cors_origin = self._reject_extension_if_unsafe(require_token=True)
        if rejected:
            return
        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            self._send_json(400, {"error": "Invalid Content-Length."}, cors_origin=cors_origin)
            return
        if length <= 0:
            self._send_json(400, {"error": "Empty request body."}, cors_origin=cors_origin)
            return
        if length > MAX_EXTENSION_JSON_BYTES:
            self._send_json(413, {"error": "JSON body exceeds 64 KB limit."}, cors_origin=cors_origin)
            return
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            self._send_json(400, {"error": "Invalid JSON body."}, cors_origin=cors_origin)
            return
        if not isinstance(payload, dict):
            self._send_json(400, {"error": "JSON body must be an object."}, cors_origin=cors_origin)
            return
        try:
            file_raw = str(payload.get("file_path") or "").strip()
            src_path = _validate_download_file_path(file_raw)
            source_url = str(payload.get("source_url") or "").strip()
            module_title = str(payload.get("module_title") or "")
            topic_title = str(payload.get("topic_title") or "")
            if _is_excluded_extension_download(source_url, src_path.name, module_title, topic_title):
                raise PermissionError("Blocked excluded assessment or graded LTI file.")
            if _is_brightspace_html_wrapper(source_url, src_path.name):
                raise ValueError(
                    "Rejected Brightspace HTML wrapper page (not a course file). "
                    "Open the course -> Content -> Table of Contents -> Download."
                )

            if src_path.suffix.lower() == ".zip":
                zip_res = _tool_app_import_brightspace_zip({
                    "zip_path": str(src_path),
                    "course_code": str(payload.get("course_code") or "").strip(),
                    "course_title": str(payload.get("course_title") or "").strip(),
                    "org_unit_id": str(payload.get("org_unit_id") or "").strip(),
                    "target_folder": str(payload.get("target_folder") or "").strip(),
                })
                summary = (zip_res.get("structuredContent") or {}).get("import_summary") or {}
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "status": "imported",
                        "course_code": summary.get("course_code", ""),
                        "course_dir": summary.get("course_dir", ""),
                        "extracted_count": summary.get("extracted_count", 0),
                    },
                    cors_origin=cors_origin,
                )
                return

            file_res = _tool_app_import_brightspace_file(payload)
            self._send_json(200, {"ok": True, **file_res}, cors_origin=cors_origin)
        except PermissionError as exc:
            self._send_json(403, {"ok": False, "error": str(exc)}, cors_origin=cors_origin)
        except FileNotFoundError as exc:
            self._send_json(404, {"ok": False, "error": str(exc)}, cors_origin=cors_origin)
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)}, cors_origin=cors_origin)
        except (OSError, RuntimeError) as exc:
            self._send_json(500, {"ok": False, "error": str(exc)}, cors_origin=cors_origin)

    def _handle_api_tool(self) -> None:
        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            self._send_json(400, {"error": "Invalid Content-Length."})
            return
        if length <= 0 or length > 2 * 1024 * 1024:
            self._send_json(400, {"error": "Invalid request body size."})
            return
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            self._send_json(400, {"error": "Invalid JSON body."})
            return
        name = payload.get("name")
        args = payload.get("arguments") or {}
        if not isinstance(args, dict):
            self._send_json(400, {"error": "Tool arguments must be an object."})
            return
        handler = TOOL_HANDLERS.get(name)
        if handler is None:
            try:
                ext_res = extension_registry.invoke_mcp_tool(
                    str(name or ""),
                    args,
                    repo_root=SCRIPTS_DIR.parent,
                    course_dir=args.get("course_dir") or None,
                )
                self._send_json(
                    200,
                    _ok_result(ext_res if isinstance(ext_res, dict) else {"ok": True, "result": ext_res}),
                )
            except LookupError:
                self._send_json(404, {"error": f"Unknown tool: {name}"})
            except (ValueError, FileNotFoundError, OSError, RuntimeError) as exc:
                self._send_json(
                    200,
                    {
                        "content": [{"type": "text", "text": str(exc)}],
                        "structuredContent": {"error": str(exc)},
                        "isError": True,
                    },
                )
            return
        try:
            res = handler(args)
            self._send_json(200, res)
        except (ValueError, FileNotFoundError, OSError, RuntimeError) as exc:
            self._send_json(
                200,
                {
                    "content": [{"type": "text", "text": str(exc)}],
                    "structuredContent": {"error": str(exc)},
                    "isError": True,
                },
            )

    def _handle_api_upload(self) -> None:
        action = (self.headers.get("X-BSS-Action") or "import_zip").strip().lower()
        if action not in {"import_zip", "compile_verify"}:
            self._send_json(400, {"error": f"Unsupported upload action: {action}"})
            return
        allowed_exts = {".zip"} if action == "import_zip" else ALLOWED_COMPILE_EXTS
        max_bytes = MAX_ZIP_UPLOAD_BYTES if action == "import_zip" else MAX_COMPILE_UPLOAD_BYTES
        try:
            safe_name, ext = _sanitize_upload_filename(self.headers.get("X-BSS-Filename") or "", allowed_exts)
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        try:
            content_len = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            self._send_json(400, {"error": "Invalid Content-Length."})
            return
        if content_len <= 0:
            self._send_json(400, {"error": "Empty upload body."})
            return
        if content_len > max_bytes:
            self._send_json(413, {"error": f"Upload exceeds max size ({max_bytes // (1024 * 1024)} MB)."})
            return

        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, prefix="bss_upload_", suffix=ext) as tmp:
                tmp_path = Path(tmp.name)
                remaining = content_len
                written = 0
                while remaining > 0:
                    chunk = self.rfile.read(min(65536, remaining))
                    if not chunk:
                        break
                    written += len(chunk)
                    if written > max_bytes:
                        self._send_json(413, {"error": "Upload size limit exceeded."})
                        return
                    tmp.write(chunk)
                    remaining -= len(chunk)

            if action == "import_zip":
                res = _tool_app_import_brightspace_zip({
                    "zip_path": str(tmp_path),
                    "course_code": (self.headers.get("X-BSS-Course-Code") or "").strip()
                    or Path(safe_name).stem,
                    "target_folder": (self.headers.get("X-BSS-Target-Folder") or "").strip(),
                })
            else:
                res = _tool_app_compile_verify({
                    "file_path": str(tmp_path),
                    "output_name": safe_name,
                    "course_dir": (self.headers.get("X-BSS-Course-Dir") or "").strip(),
                    "threshold": float(self.headers.get("X-BSS-Threshold") or "80"),
                    "ephemeral_upload": True,
                })
            self._send_json(200, res)
        except (ValueError, FileNotFoundError, OSError, RuntimeError) as exc:
            self._send_json(
                200,
                {
                    "content": [{"type": "text", "text": str(exc)}],
                    "structuredContent": {"error": str(exc)},
                    "isError": True,
                },
            )
        finally:
            if tmp_path is not None and tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass


def serve_http(
    host: str = "127.0.0.1",
    port: int = 9495,
    open_browser: bool = False,
    courses_root: str | None = None,
) -> StudyPanelHTTPServer:
    """Create and bind the loopback-only HTTP server for standalone browser mode."""
    if not is_loopback_host(host):
        raise ValueError(f"Refusing non-loopback host '{host}'. Only loopback hosts are allowed.")
    if courses_root:
        os.environ["BRIGHTSPACE_COURSES_ROOT"] = courses_root
    global _ACTIVE_HTTP_PORT
    token = secrets.token_urlsafe(32)
    server = StudyPanelHTTPServer((host, port), token, port)
    actual_port = server.server_address[1]
    server.bound_port = actual_port
    _ACTIVE_HTTP_PORT = actual_port
    if open_browser:
        webbrowser.open(f"http://{host}:{actual_port}", new=2)
    return server


def _pid_file_path(port: int) -> Path:
    return Path.home() / ".brightspace-study-sync" / f"study_panel_{port}.pid"


def _is_port_bound(host: str, port: int) -> bool:
    if port <= 0:
        return False
    try:
        with socket.create_connection((host, port), timeout=0.5):
            return True
    except OSError:
        return False


def _stop_background_server(port: int) -> int:
    pid_path = _pid_file_path(port)
    if not pid_path.is_file():
        print(f"No PID file found for port {port}.", flush=True)
        return 0
    try:
        pid = int(pid_path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        pid_path.unlink(missing_ok=True)
        print(f"Removed invalid PID file for port {port}.", flush=True)
        return 0

    try:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/PID", str(pid), "/F"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        else:
            os.kill(pid, signal.SIGTERM)
    except OSError:
        pass
    pid_path.unlink(missing_ok=True)
    print(f"Stopped Study Panel server (PID {pid}) on port {port}.", flush=True)
    return 0


def _launch_background_server(
    host: str,
    port: int,
    open_browser: bool,
    courses_root: str,
) -> int:
    if not is_loopback_host(host):
        print(f"Refusing non-loopback host '{host}'. Only loopback hosts are allowed.", file=sys.stderr)
        return 2
    if _is_port_bound(host, port):
        print(f"Brightspace Study Panel is already running at http://{host}:{port}", flush=True)
        return 0

    exe = Path(sys.executable)
    if os.name == "nt":
        pyw = exe.with_name("pythonw.exe")
        python_bin = str(pyw if pyw.is_file() else exe)
    else:
        python_bin = str(exe)

    cmd = [python_bin, str(Path(__file__).resolve()), "--serve", "--host", host, "--port", str(port)]
    if open_browser:
        cmd.append("--open")
    if courses_root:
        cmd.extend(["--courses-root", courses_root])

    popen_kwargs: dict[str, Any] = {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if os.name == "nt":
        popen_kwargs["creationflags"] = (
            getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            | getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
        )
    else:
        popen_kwargs["start_new_session"] = True

    proc = subprocess.Popen(cmd, **popen_kwargs)
    pid_path = _pid_file_path(port)
    pid_path.parent.mkdir(parents=True, exist_ok=True)
    pid_path.write_text(str(proc.pid), encoding="utf-8")
    print(f"Started Brightspace Study Panel in background (PID {proc.pid}) at http://{host}:{port}", flush=True)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Brightspace Study Sync MCP & Standalone Panel Server")
    parser.add_argument("--serve", action="store_true", help="Run loopback HTTP server for standalone browser mode.")
    parser.add_argument("--background", action="store_true", help="Launch standalone server detached without a console window.")
    parser.add_argument("--stop", action="store_true", help="Stop a background standalone server using its PID file.")
    parser.add_argument("--host", default="127.0.0.1", help="Loopback bind host (default: 127.0.0.1).")
    parser.add_argument("--port", type=int, default=9495, help="Loopback bind port (default: 9495).")
    parser.add_argument("--open", action="store_true", help="Open the standalone panel in the default browser.")
    parser.add_argument("--courses-root", default="", help="Override BRIGHTSPACE_COURSES_ROOT.")
    args = parser.parse_args(argv)

    if args.stop:
        return _stop_background_server(args.port)

    if not args.serve:
        serve_stdio()
        return 0

    if args.background:
        return _launch_background_server(
            host=args.host,
            port=args.port,
            open_browser=args.open,
            courses_root=args.courses_root,
        )

    try:
        server = serve_http(
            host=args.host,
            port=args.port,
            open_browser=args.open,
            courses_root=args.courses_root or None,
        )
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    pid_path = _pid_file_path(server.bound_port)
    pid_path.parent.mkdir(parents=True, exist_ok=True)
    pid_path.write_text(str(os.getpid()), encoding="utf-8")
    print(f"Brightspace Study Panel listening at http://{args.host}:{server.bound_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        pid_path.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
