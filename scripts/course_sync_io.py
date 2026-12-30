#!/usr/bin/env python3
"""Pure stdlib I/O, path sanitization, hashing, and profile helpers for course_sync."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from strictness import (  # noqa: E402
    DISCOVERY_QUARANTINE_CATEGORY,
    is_discovery_quarantined,
)

CATEGORY_DIRS: list[tuple[str, str]] = [
    ("00-Course-Info", "INFO"),
    ("01-Lectures", "L"),
    ("02-Tutorials-Labs", "T"),
    ("03-Assignments-Projects", "A"),
    ("04-Readings-References", "R"),
    ("05-Review", "REV"),
    ("99-Unsorted", "U"),
]

CATEGORY_PREFIX: dict[str, str] = dict(CATEGORY_DIRS)

WORKSPACE_EXTRA_DIRS = (
    "pages",
    "pages/links",
    "notes",
    "notes/summaries",
    "notes/study-sets",
    "style-guides",
)

WINDOWS_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *{f"COM{i}" for i in range(1, 10)},
    *{f"LPT{i}" for i in range(1, 10)},
}

EXCLUDED_TYPE_IDENTIFIERS = {"quiz", "survey", "exam"}

VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}

RECOMMENDED_MAX_NLM_SOURCES = 45

NOTEBOOKLM_ALLOWED_EXTENSIONS = {
    ".pdf",
    ".md",
    ".txt",
    ".docx",
    ".pptx",
    ".mp3",
    ".m4a",
    ".jpg",
    ".jpeg",
    ".png",
}

NOTEBOOKLM_FORBIDDEN_PATHS = (
    "manifest.json",
    "sync_report.md",
    "course_config.json",
    "agents.md",
    "claude.md",
    "course_index.md",
    "deadlines.md",
    "course.ics",
    "notebooklm_custom_instructions.txt",
    ".brightspace-sync",
    ".sync_staging/gemini_handoff",
    ".sync_staging",
    "style-guides",
    ".claude",
    "03-discovery-reports",
    "notes",
)

LOCK_MODES = {"strict_notebooklm", "local_and_notebooklm", "local_only"}
STUDY_STYLES = {"exam_cram", "deep_conceptual", "flashcards", "balanced"}
NOTION_THEMES = {"swamp_frog", "clean_minimal", "clone_template"}
VALID_WORKFLOW_MODES = ("antigravity_default", "gemini_offload")
VALID_STORAGE_MODES = ("google_drive", "local")
GEMINI_DRIVE_MAX_BYTES = 10 * 1024 * 1024


def utc_now_iso() -> str:
    """Return current UTC timestamp formatted as ISO-8601."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def save_json_atomic(path: Path, data: dict[str, Any]) -> None:
    """Atomically write JSON data to disk using a temporary file and os.replace."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target.name}.",
        suffix=".tmp",
        dir=str(target.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        last_err: PermissionError | None = None
        for attempt in range(5):
            try:
                os.replace(tmp_path, target)
                last_err = None
                break
            except PermissionError as exc:
                last_err = exc
                time.sleep(0.01 * (attempt + 1))
        if last_err is not None:
            raise last_err
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def load_course_state(course_dir: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """Load (course_config, manifest) from a course workspace directory."""
    cdir = Path(course_dir)
    config_path = cdir / "course_config.json"
    manifest_path = cdir / "manifest.json"
    if not config_path.exists():
        raise FileNotFoundError(f"Missing course_config.json in {cdir}")
    if not manifest_path.exists():
        raise FileNotFoundError(f"Missing manifest.json in {cdir}")
    with config_path.open("r", encoding="utf-8") as fh:
        config = json.load(fh)
    with manifest_path.open("r", encoding="utf-8") as fh:
        manifest = json.load(fh)
    return config, manifest


def is_primary_local_path(local_path: Any) -> bool:
    """Return True if local_path is a safe relative path strictly inside sources/ or pages/."""
    if not isinstance(local_path, str):
        return False
    norm = local_path.strip().replace("\\", "/").lstrip("./")
    low = norm.lower()
    if not norm or ".." in norm.split("/"):
        return False
    if not low.startswith(("sources/", "pages/")):
        return False
    if low.startswith(("style-guides/", "notes/", f"sources/{DISCOVERY_QUARANTINE_CATEGORY.lower()}/")):
        return False
    return not any(
        low == p or low.endswith(f"/{p}") or f"/{p}/" in low or low.startswith(f"{p}/")
        for p in NOTEBOOKLM_FORBIDDEN_PATHS
    )


def resolve_source_group(item: dict[str, Any]) -> str:
    """Resolve smart Drive-aligned source group for a manifest item."""
    lp = str(item.get("local_path") or "").replace("\\", "/").lstrip("./")
    lp_low = lp.lower()
    cat = str(item.get("category") or "").strip()
    if is_discovery_quarantined(item):
        return DISCOVERY_QUARANTINE_CATEGORY
    if lp.startswith("sources/01-Base-Papers/") or cat == "01-Base-Papers":
        return "01-Base-Papers"
    if lp.startswith("sources/02-Secondary-Sources/") or cat == "02-Secondary-Sources":
        return "02-Secondary-Sources"
    if any(
        lp_low == p or lp_low.endswith(f"/{p}") or f"/{p}/" in lp_low or lp_low.startswith(f"{p}/")
        for p in NOTEBOOKLM_FORBIDDEN_PATHS
    ) or item.get("is_primary_source") is False:
        return "Project Context"
    if lp.startswith("pages/") or cat == "pages":
        return "pages"
    return cat or "99-Unsorted"


def get_profile_path() -> Path:
    """Return user profile path (respecting BRIGHTSPACE_PROFILE_PATH override)."""
    override = os.environ.get("BRIGHTSPACE_PROFILE_PATH", "").strip()
    if override:
        return Path(override).expanduser()
    return Path.home() / ".brightspace-study-sync" / "profile.json"


def load_user_profile() -> dict[str, Any]:
    """Load saved per-user onboarding defaults if present."""
    p = get_profile_path()
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_user_profile(data: dict[str, Any]) -> Path:
    """Save user onboarding preferences outside any course or plugin repo."""
    p = get_profile_path()
    save_json_atomic(p, data)
    return p


def validate_downloaded_file(path: Path) -> tuple[bool, str]:
    """Screen 2 integrity gate: reject empty files, HTML SSO redirects, and bad headers."""
    try:
        if not path.is_file():
            return False, "File missing on disk"
        size = path.stat().st_size
        if size == 0:
            return False, "Empty 0-byte download"
        with path.open("rb") as fh:
            head = fh.read(1024)
    except OSError as exc:
        return False, f"Unreadable download ({exc})"

    ext = path.suffix.lower()
    if ext in {".docx", ".pptx", ".xlsx", ".zip"}:
        if not (head.startswith(b"PK\x03\x04") or head.startswith(b"PK\x05\x06")):
            return False, f"Invalid ZIP/Office header for {ext}"
        return True, "ok"
    if ext == ".pdf":
        if not head.lstrip().startswith(b"%PDF-"):
            return False, "Missing %PDF- header"
        return True, "ok"
    head_low = head.lstrip().lower()
    html_markers = (b"<!doctype html", b"<html", b"<head", b"<title>sign in", b"shibboleth", b"microsoftonline")
    if ext not in {".html", ".htm", ".md", ".txt"} and any(m in head_low for m in html_markers):
        return False, "HTML login/SSO redirect captured instead of file"
    return True, "ok"


def sanitize_windows_segment(name: str, fallback: str = "item") -> str:
    """Sanitize a filename stem or path segment for Windows and POSIX."""
    raw_stripped = name.strip()
    if (
        raw_stripped.upper().endswith("_FILE")
        and raw_stripped[:-5].upper() in WINDOWS_RESERVED_NAMES
    ):
        return f"{raw_stripped[:-5]}_file"
    cleaned = re.sub(r'[<>:"/\\|?*&\x00-\x1f]+', " ", name)
    cleaned = re.sub(r"[\s_]+", "-", cleaned.strip())
    cleaned = re.sub(r"-{2,}", "-", cleaned).strip(".- ")
    if not cleaned:
        cleaned = fallback
    if cleaned.upper() in WINDOWS_RESERVED_NAMES:
        cleaned = f"{cleaned}_file"
    return cleaned[:100].rstrip(".- ") or fallback


def sanitize_windows_filename(filename: str) -> str:
    """Sanitize a full filename (stem + extension) for Windows filesystems."""
    p = Path(filename)
    ext = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "", p.suffix)
    stem = re.sub(r'[<>:"/\\|?*&\x00-\x1f]+', "-", p.stem)
    stem = re.sub(r"\s+", "-", stem.strip())
    stem = re.sub(r"-{2,}", "-", stem).strip(".- ") or "file"
    if stem.upper() in WINDOWS_RESERVED_NAMES:
        stem = f"{stem}_file"
    stem = stem[:120].rstrip(".- ") or "file"
    return f"{stem}{ext}"


def slugify(text: str, fallback: str = "item") -> str:
    """Create a lowercase URL/path-safe slug with Windows reserved-name protection."""
    lowered = text.lower()
    lowered = re.sub(r"[^a-z0-9]+", "-", lowered).strip("-")
    if not lowered:
        lowered = fallback
    if lowered.upper() in WINDOWS_RESERVED_NAMES:
        lowered = f"{lowered}-file"
    return lowered[:80].strip("-") or fallback


def compute_sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_sha256_bytes(data: bytes) -> str:
    """Compute SHA-256 hex digest of raw bytes."""
    return hashlib.sha256(data).hexdigest()
