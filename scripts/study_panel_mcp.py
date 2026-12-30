#!/usr/bin/env python3
"""Stdio MCP server and MCP App host for the Brightspace Study Sources panel."""

from __future__ import annotations

import argparse
import copy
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
from pathlib import Path
from typing import Any, BinaryIO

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
import extension_registry  # noqa: E402
import ui_style  # noqa: E402

from study_panel_tools import (  # noqa: E402,F401
    APP_RESOURCE_URI,
    CSP_META,
    MAX_VIEWER_BYTES,
    PANEL_HTML_PATH,
    RESOURCE_DEFINITION,
    SERVER_INFO,
    TOOL_DEFINITIONS,
    TOOL_MANIFEST_PATH,
    VALID_LOCK_MODES,
    VIEWABLE_STUDIO_EXTS,
    _load_plugin_version,
    filter_tools_for_profile,
    get_default_profile_tool_names,
    load_tool_manifest,
)
from study_panel_state import (  # noqa: E402,F401
    _IGNORED_FOLDER_NAMES,
    _SEMESTER_FOLDER_RE,
    _can_enable_item,
    _compact_extensions_list,
    _has_course_or_semester_marker,
    _infer_studio_kind,
    _is_explicit_courses_root,
    _panel_style_payload,
    _read_course_summary,
    _resolve_effective_courses_root,
    _resolve_extra_roots,
    _validate_folder_name,
    discover_course_folders,
    discover_courses,
    list_studio_outputs,
    resolve_courses_root,
)
from study_panel_http import (  # noqa: E402,F401
    StudyPanelHTTPHandler,
    StudyPanelHTTPServer,
    _inject_session_token,
    _is_valid_loopback_host_header,
    _is_valid_loopback_origin,
    _jsonrpc_error,
    _jsonrpc_result,
    _read_exact,
    is_loopback_host,
    read_message,
    write_message,
)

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
        "style": {
            "preset": resolved_style["preset"],
            "density": resolved_style["density"],
            "panel": _panel_style_payload(resolved_style),
        },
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
                provenance_loss_confirmed=bool(args.get("provenance_loss_confirmed", False)),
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
    if not _DRIVE_FILE_ID_RE.match(str(folder_id or "").strip()):
        _set_drive_sync_status(course_dir_str, "offline", "Invalid Google Drive folder_id.")
        return
    gdrive_exe = shutil.which("gdrive") or "gdrive"
    try:
        proc = subprocess.run(
            [gdrive_exe, "readonly", "ls", folder_id, "--max", "0", "--json"],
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
                if mime == "application/vnd.google-apps.folder" or fname.lower() in NOTEBOOKLM_FORBIDDEN_PATHS:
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


_DRIVE_FILE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{7,127}$")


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
        return _ok_result({
            "ok": True,
            "file_type": "md",
            "af3_score": af3_score,
            "below_threshold_count": below,
            "output_path": str(out_docx),
            "status": "verified" if below == 0 else "review_needed",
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

        save_json_atomic(style_path, existing)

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
        visible_tools = filter_tools_for_profile(TOOL_DEFINITIONS)
        return _jsonrpc_result(req_id, {"tools": [*visible_tools, *ext_tools]})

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
