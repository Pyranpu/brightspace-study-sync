#!/usr/bin/env python3
"""Tool schemas, resource definitions, and TOOL_MANIFEST.json profile filtering."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from course_sync import (  # noqa: E402
    STRICTNESS_LEVELS,
    VALID_LENGTH_MODES,
)

REPO_ROOT = SCRIPTS_DIR.parent
APP_RESOURCE_URI = "ui://brightspace-study-sync/panel.html"
PANEL_HTML_PATH = REPO_ROOT / "ui" / "dist" / "panel.html"
TOOL_MANIFEST_PATH = REPO_ROOT / "TOOL_MANIFEST.json"
VALID_LOCK_MODES = {"strict_notebooklm", "local_and_notebooklm", "local_only"}
VIEWABLE_STUDIO_EXTS = {".md", ".txt", ".csv", ".json", ".html"}
MAX_VIEWER_BYTES = 120_000
CSP_META = {"connectDomains": [], "resourceDomains": []}


def _load_plugin_version(default: str = "0.8.4") -> str:
    manifest_path = REPO_ROOT / "plugin.json"
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        version = str(data.get("version") or default).strip()
        return version or default
    except (OSError, ValueError, TypeError):
        return default


SERVER_INFO = {"name": "brightspace-study-sync-panel", "version": _load_plugin_version()}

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
        "name": "app_reveal_source",
        "description": "Reveal a local source file in the OS file explorer or open a Google Drive file in the browser.",
        "inputSchema": {
            "type": "object",
            "required": ["course_dir", "mode"],
            "properties": {
                "course_dir": {"type": "string"},
                "mode": {"type": "string", "enum": ["local", "drive"]},
                "local_path": {"type": "string"},
                "open_file": {"type": "boolean"},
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


def load_tool_manifest(manifest_path: Path | None = None) -> dict[str, Any]:
    """Load TOOL_MANIFEST.json from repo root, returning an empty dict if missing."""
    path = manifest_path or TOOL_MANIFEST_PATH
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def get_default_profile_tool_names(manifest_path: Path | None = None) -> set[str]:
    """Return tool names flagged default_profile=true in TOOL_MANIFEST.json."""
    manifest = load_tool_manifest(manifest_path)
    entries = manifest.get("tools")
    if not isinstance(entries, list):
        return {str(t.get("name")) for t in TOOL_DEFINITIONS if t.get("name")}
    return {
        str(entry["name"])
        for entry in entries
        if isinstance(entry, dict) and entry.get("name") and entry.get("default_profile") is True
    }


def filter_tools_for_profile(
    tool_definitions: list[dict[str, Any]],
    profile: str | None = None,
    manifest_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Filter built-in tool schemas to default_profile unless BSS_MCP_PROFILE=full."""
    active_profile = (
        profile if profile is not None else os.environ.get("BSS_MCP_PROFILE", "default")
    ).strip().lower()
    if active_profile == "full":
        return list(tool_definitions)
    allowed = get_default_profile_tool_names(manifest_path)
    return [t for t in tool_definitions if t.get("name") in allowed]
