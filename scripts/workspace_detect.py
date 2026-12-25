#!/usr/bin/env python3
"""Core workspace scope and companion-plugin detection helpers.

Pure Python 3.10+ standard library only.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

COMPANION_PLUGIN_DIRS: tuple[str, ...] = ("ponytail", "agy-fast", "usage-monitor")


def detect_companion_plugins(plugins_root: Path | None = None) -> dict[str, bool]:
    """Detect whether external companion plugins exist under ~/.gemini/config/plugins."""
    root = (
        Path(plugins_root).expanduser()
        if plugins_root is not None
        else Path.home() / ".gemini" / "config" / "plugins"
    )
    return {name: (root / name).is_dir() for name in COMPANION_PLUGIN_DIRS}


def detect_workspace_scope(
    workspace_dir: Path | None = None, max_parent_levels: int = 3
) -> dict[str, Any]:
    """Classify the active directory as course_folder, main_plugin_repo, or out_of_folder."""
    base = Path(workspace_dir).expanduser() if workspace_dir is not None else Path.cwd()
    try:
        current = base.resolve()
    except OSError:
        current = base
    if current.is_file():
        current = current.parent

    levels = max(0, int(max_parent_levels))
    for _ in range(levels + 1):
        course_cfg = current / "course_config.json"
        if course_cfg.is_file():
            cfg: dict[str, Any] = {}
            try:
                raw = json.loads(course_cfg.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    cfg = raw
            except (OSError, json.JSONDecodeError):
                cfg = {}
            code = str(cfg.get("course_code") or current.name).strip()
            title = str(cfg.get("course_title") or "").strip()
            return {
                "scope": "course_folder",
                "root_dir": str(current),
                "label": "Course Folder",
                "course_code": code,
                "course_title": title,
            }

        plugin_manifest = current / "plugin.json"
        if plugin_manifest.is_file():
            try:
                manifest_data = json.loads(plugin_manifest.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                manifest_data = {}
            if (
                isinstance(manifest_data, dict)
                and manifest_data.get("name") == "brightspace-study-sync"
            ):
                return {
                    "scope": "main_plugin_repo",
                    "root_dir": str(current),
                    "label": "Main Plugin Project",
                }

        parent = current.parent
        if parent == current:
            break
        current = parent

    return {
        "scope": "out_of_folder",
        "root_dir": None,
        "label": "Quick Refine (No Folder Context)",
    }
