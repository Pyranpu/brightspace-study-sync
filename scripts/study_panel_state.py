#!/usr/bin/env python3
"""Pure stdlib course discovery, folder validation, and Studio output helpers."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from course_sync import (  # noqa: E402
    is_item_nlm_supported,
    load_user_profile,
)
import extension_registry  # noqa: E402
from study_panel_tools import VIEWABLE_STUDIO_EXTS  # noqa: E402
import ui_style  # noqa: E402

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_IGNORED_FOLDER_NAMES = {"node_modules", "__pycache__", ".git", ".sync_staging"}
_SEMESTER_FOLDER_RE = re.compile(
    r"(?:^|[^a-z])(?:winter|summer|fall|spring|term|semester|courses?|brightspace)(?:$|[^a-z])"
    r"|(?:^|[^0-9])20\d{2}[159](?:$|[^0-9])",
    re.IGNORECASE,
)


def _load_profile() -> dict[str, Any]:
    mcp = sys.modules.get("study_panel_mcp")
    loader = getattr(mcp, "load_user_profile", None) if mcp is not None else None
    if callable(loader):
        return loader()
    return load_user_profile()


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
    profile_root = str(_load_profile().get("courses_root") or "").strip()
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
    profile_root = str(_load_profile().get("courses_root") or "").strip()
    if profile_root and "${" not in profile_root:
        cand_root = Path(profile_root).expanduser()
        if cand_root.is_dir():
            return True
    return False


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
        profile_extra = _load_profile().get("extra_roots")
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
