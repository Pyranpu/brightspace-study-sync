#!/usr/bin/env python3
"""Pure stdlib Brightspace course workspace manager and manifest sync planner."""

from __future__ import annotations

import argparse
import hashlib
import html
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from typing import Any
from urllib.parse import unquote, urlparse
import xml.etree.ElementTree as ET
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timezone

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from anki_sync import (  # noqa: E402
    ANKICONNECT_URL,
    DEFAULT_NOTETYPE,
    _load_cards_json,
    push_image_occlusion,
    push_notes_to_anki,
)
from instructions_builder import (  # noqa: E402
    INSTRUCTION_MODES,
    MAX_CUSTOM_INSTRUCTIONS_CHARS,
    VALID_LENGTH_MODES,
    build_custom_instructions_bundle,
    build_notebook_summary,
    write_custom_instructions_file,
)
from research_pipeline import (  # noqa: E402
    DEEP_RESEARCH_MODEL,
    DEEP_RESEARCH_TIERS,
    build_retrieve_plan,
    cascade_open_access_retrieval,
    extract_candidate_references,
    run_deep_research,
    verify_reference_crossref_openalex,
)
from strictness import (  # noqa: E402
    DISCOVERY_QUARANTINE_CATEGORY,
    HARD_STOP_BANNER_L2,
    HARD_STOP_BANNER_L3,
    LEVEL_TO_LOCK_MODE,
    STRICTNESS_LEVELS,
    default_rubric_quotas,
    evaluate_rubric_quotas,
    format_hard_stop_brick,
    is_discovery_quarantined,
    migrate_strictness_config,
    set_strictness_level,
    validate_brick_response,
)
import extension_registry  # noqa: E402
import ui_style  # noqa: E402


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
    "AGENTS.md",
    "CLAUDE.md",
    "COURSE_INDEX.md",
    "DEADLINES.md",
    "course.ics",
    "notebooklm_custom_instructions.txt",
    ".brightspace-sync",
    ".claude",
    "style-guides",
    "03-Discovery-Reports",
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
    if not norm or ".." in norm.split("/"):
        return False
    if not norm.startswith(("sources/", "pages/")):
        return False
    if norm.startswith(("style-guides/", "notes/", f"sources/{DISCOVERY_QUARANTINE_CATEGORY}/")):
        return False
    return not any(norm == p or norm.endswith(f"/{p}") for p in NOTEBOOKLM_FORBIDDEN_PATHS)


def resolve_source_group(item: dict[str, Any]) -> str:
    """Resolve smart Drive-aligned source group for a manifest item."""
    lp = str(item.get("local_path") or "").replace("\\", "/").lstrip("./")
    cat = str(item.get("category") or "").strip()
    if is_discovery_quarantined(item):
        return DISCOVERY_QUARANTINE_CATEGORY
    if lp.startswith("sources/01-Base-Papers/") or cat == "01-Base-Papers":
        return "01-Base-Papers"
    if lp.startswith("sources/02-Secondary-Sources/") or cat == "02-Secondary-Sources":
        return "02-Secondary-Sources"
    if any(lp == p or lp.endswith(f"/{p}") for p in NOTEBOOKLM_FORBIDDEN_PATHS) or item.get("is_primary_source") is False:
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


class HTMLToMarkdownParser(HTMLParser):
    """Lightweight stdlib HTML-to-Markdown converter for Brightspace pages."""

    SKIP_TAGS = {"script", "style", "noscript"}
    BLOCK_TAGS = {"p", "div", "section", "article", "header", "footer", "main"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []
        self._skip_depth = 0
        self._list_stack: list[tuple[str, int]] = []
        self._in_pre = False
        self._in_code = False
        self._link_href: str | None = None
        self._link_text: list[str] = []
        self._in_blockquote = False
        self._table_row: list[str] = []
        self._in_table_cell = False
        self._cell_parts: list[str] = []
        self._is_header_row = False

    def _emit(self, text: str) -> None:
        if self._link_href is not None:
            self._link_text.append(text)
        elif self._in_table_cell:
            self._cell_parts.append(text)
        else:
            self._parts.append(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in self.SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return

        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            level = int(tag[1])
            self._emit(f"\n\n{'#' * level} ")
        elif tag in self.BLOCK_TAGS:
            self._emit("\n\n")
        elif tag == "br":
            self._emit("\n")
        elif tag == "hr":
            self._emit("\n\n---\n\n")
        elif tag == "blockquote":
            self._in_blockquote = True
            self._emit("\n\n> ")
        elif tag == "ul":
            self._list_stack.append(("ul", 0))
            self._emit("\n")
        elif tag == "ol":
            self._list_stack.append(("ol", 0))
            self._emit("\n")
        elif tag == "li":
            indent = "  " * max(0, len(self._list_stack) - 1)
            if self._list_stack and self._list_stack[-1][0] == "ol":
                kind, count = self._list_stack[-1]
                count += 1
                self._list_stack[-1] = (kind, count)
                self._emit(f"\n{indent}{count}. ")
            else:
                self._emit(f"\n{indent}- ")
        elif tag in {"strong", "b"}:
            self._emit("**")
        elif tag in {"em", "i"}:
            self._emit("*")
        elif tag == "pre":
            self._in_pre = True
            self._emit("\n\n```\n")
        elif tag == "code":
            self._in_code = True
            if not self._in_pre:
                self._emit("`")
        elif tag == "a":
            self._link_href = attr_map.get("href", "").strip()
            self._link_text = []
        elif tag == "tr":
            self._table_row = []
            self._is_header_row = False
        elif tag in {"th", "td"}:
            self._in_table_cell = True
            self._cell_parts = []
            if tag == "th":
                self._is_header_row = True

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in self.SKIP_TAGS:
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if self._skip_depth > 0:
            return

        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"} or tag in self.BLOCK_TAGS:
            self._emit("\n\n")
        elif tag == "blockquote":
            self._in_blockquote = False
            self._emit("\n\n")
        elif tag in {"ul", "ol"}:
            if self._list_stack:
                self._list_stack.pop()
            self._emit("\n\n")
        elif tag in {"strong", "b"}:
            self._emit("**")
        elif tag in {"em", "i"}:
            self._emit("*")
        elif tag == "pre":
            self._in_pre = False
            self._emit("\n```\n\n")
        elif tag == "code":
            if not self._in_pre:
                self._emit("`")
            self._in_code = False
        elif tag == "a":
            label = re.sub(r"\s+", " ", "".join(self._link_text)).strip()
            href = self._link_href or ""
            self._link_href = None
            self._link_text = []
            if href and label:
                self._emit(f"[{label}]({href})")
            elif label:
                self._emit(label)
            elif href:
                self._emit(href)
        elif tag in {"th", "td"}:
            cell_txt = re.sub(r"\s+", " ", "".join(self._cell_parts)).strip()
            self._table_row.append(cell_txt)
            self._in_table_cell = False
            self._cell_parts = []
        elif tag == "tr":
            if self._table_row:
                self._parts.append("\n| " + " | ".join(self._table_row) + " |")
                if self._is_header_row:
                    sep = " | ".join("---" for _ in self._table_row)
                    self._parts.append(f"\n| {sep} |")
                self._table_row = []

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        if self._in_pre:
            self._emit(data)
            return
        cleaned = re.sub(r"[ \t\r\n]+", " ", data)
        if not cleaned.strip():
            if self._parts and not self._parts[-1].endswith((" ", "\n")):
                self._emit(" ")
            return
        self._emit(cleaned)

    def get_markdown(self) -> str:
        raw = "".join(self._parts)
        lines = [line.rstrip() for line in raw.splitlines()]
        joined = "\n".join(lines)
        joined = re.sub(r"\n{3,}", "\n\n", joined)
        return joined.strip() + "\n" if joined.strip() else ""


def html_to_markdown(html_text: str) -> str:
    """Convert an HTML document string to clean Markdown."""
    parser = HTMLToMarkdownParser()
    parser.feed(html_text)
    parser.close()
    return parser.get_markdown()


def _extract_html_from_zip(zip_path: Path) -> str | None:
    """Extract primary HTML content from a Brightspace .html.zip bundle."""
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            candidates = [
                info
                for info in zf.infolist()
                if not info.is_dir()
                and not info.filename.startswith("__MACOSX/")
                and info.filename.lower().endswith((".html", ".htm"))
            ]
            if not candidates:
                return None
            chosen = min(
                candidates,
                key=lambda info: (1 if "/" in info.filename.strip("/") else 0, -info.file_size),
            )
            raw_html = zf.read(chosen.filename).decode("utf-8", errors="replace")
            return raw_html if raw_html.strip() else None
    except (OSError, zipfile.BadZipFile):
        return None


def _extract_docx_title(path: Path) -> str:
    """Sniff embedded title from docProps/core.xml dc:title and first w:p text."""
    parts: list[str] = []
    with zipfile.ZipFile(path, "r") as zf:
        if "docProps/core.xml" in zf.namelist():
            root = ET.fromstring(zf.read("docProps/core.xml"))
            ns = {"dc": "http://purl.org/dc/elements/1.1/"}
            title_el = root.find(".//dc:title", ns)
            if title_el is not None and title_el.text and title_el.text.strip():
                parts.append(title_el.text.strip())
        if "word/document.xml" in zf.namelist():
            doc_root = ET.fromstring(zf.read("word/document.xml"))
            ns_w = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
            for p_el in doc_root.findall(".//w:body//w:p", ns_w):
                txt = "".join(t.text or "" for t in p_el.findall(".//w:t", ns_w)).strip()
                if txt:
                    parts.append(txt)
                    break
    return " ".join(parts).strip()


def _extract_pptx_title(path: Path) -> str:
    """Sniff embedded title from docProps/core.xml dc:title and slide1.xml text."""
    parts: list[str] = []
    with zipfile.ZipFile(path, "r") as zf:
        if "docProps/core.xml" in zf.namelist():
            root = ET.fromstring(zf.read("docProps/core.xml"))
            ns = {"dc": "http://purl.org/dc/elements/1.1/"}
            title_el = root.find(".//dc:title", ns)
            if title_el is not None and title_el.text and title_el.text.strip():
                parts.append(title_el.text.strip())
        if "ppt/slides/slide1.xml" in zf.namelist():
            s_root = ET.fromstring(zf.read("ppt/slides/slide1.xml"))
            ns_a = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
            slide_texts = [
                (t.text or "").strip()
                for t in s_root.findall(".//a:t", ns_a)
                if (t.text or "").strip()
            ]
            if slide_texts:
                parts.append(" ".join(slide_texts[:3]))
    return " ".join(parts).strip()


_GENERIC_PDF_META_RE = re.compile(
    r"^(?:microsoft\s+(?:powerpoint|word|excel)|powerpoint\s+presentation|slide\s*\d+|untitled|presentation\d*|document\d*)$",
    flags=re.IGNORECASE,
)
_COVER_BOILERPLATE_RE = re.compile(
    r"(?:^(?:\d{1,3}|page\s*\d+|slide\s*\d+)$"
    r"|^[A-Z]{2,5}[\s._-]*\d{3,5}[A-Z]?$"
    r"|\b(?:university\s+of|uottawa|carleton|faculty\s+of|department\s+of|school\s+of)\b"
    r"|\b(?:semester|fall|winter|summer|spring)\s+(?:19|20)\d{2}\b"
    r"|\b(?:instructor|professor|dr\.|prof\.)\b)",
    flags=re.IGNORECASE,
)
_BULLET_START_RE = re.compile(r"^(?:[\u2022\u25cf\u25aa\u25e6\u2013\u2014\-\*\+]|\d+[.)]|[a-z]\))\s*")
_DANGLING_CONNECTOR_RE = re.compile(
    r"\b(?:in|in\s+a|in\s+the|of|of\s+the|for|and|or|to|with|on|the|a|an|by|from)$",
    flags=re.IGNORECASE,
)
_SMALL_TITLE_WORDS = {"a", "an", "and", "as", "at", "by", "for", "from", "in", "of", "on", "or", "the", "to", "with"}


def _smart_title_case(text: str) -> str:
    """Normalize ALL-CAPS or all-lowercase headings while preserving acronyms like 2D, FDM, FEM."""
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    if not cleaned:
        return ""
    letters = [ch for ch in cleaned if ch.isalpha()]
    if not letters:
        return cleaned
    upper_ratio = sum(1 for ch in letters if ch.isupper()) / len(letters)
    lower_ratio = sum(1 for ch in letters if ch.islower()) / len(letters)
    if upper_ratio < 0.85 and lower_ratio < 0.90:
        return cleaned
    words = cleaned.split(" ")
    out: list[str] = []
    for idx, w in enumerate(words):
        low = w.lower()
        if idx > 0 and low in _SMALL_TITLE_WORDS:
            out.append(low)
        elif re.match(r"^\d+[A-Za-z]+$", w):
            out.append(w.upper())
        else:
            out.append(w.capitalize())
    return " ".join(out)


def _is_boilerplate_heading_line(line: str, course_code: str = "", course_title: str = "") -> bool:
    s = re.sub(r"\s+", " ", (line or "").strip())
    if not s or len(s) < 3:
        return True
    if _COVER_BOILERPLATE_RE.search(s):
        return True
    norm_s = re.sub(r"[^a-z0-9]+", "", s.lower())
    if course_code:
        norm_code = re.sub(r"[^a-z0-9]+", "", course_code.lower())
        if norm_code and (norm_s == norm_code or norm_s.startswith(norm_code) and len(norm_s) <= len(norm_code) + 4):
            return True
    if course_title:
        ct_tokens = {tok for tok in re.findall(r"[a-z]{3,}", course_title.lower()) if tok not in _SMALL_TITLE_WORDS}
        ln_tokens = {tok for tok in re.findall(r"[a-z]{3,}", s.lower()) if tok not in _SMALL_TITLE_WORDS}
        if ln_tokens and ct_tokens and len(ln_tokens & ct_tokens) >= max(1, len(ln_tokens)):
            return True
    return False


def _extract_heading_from_page_lines(
    lines: list[str], course_code: str = "", course_title: str = ""
) -> str:
    """Pick the top 1-2 heading lines before the first bullet or body paragraph."""
    collected: list[str] = []
    for raw in lines[:12]:
        ln = re.sub(r"\s+", " ", (raw or "").strip())
        if not ln:
            continue
        if _BULLET_START_RE.match(ln):
            if collected:
                break
            continue
        if _is_boilerplate_heading_line(ln, course_code=course_code, course_title=course_title):
            continue
        if len(ln) > 75:
            if collected:
                break
            continue
        if not collected:
            collected.append(ln)
            if len(ln) >= 26 and not _DANGLING_CONNECTOR_RE.search(ln):
                break
        else:
            prev = collected[-1]
            if _DANGLING_CONNECTOR_RE.search(prev) or (prev.isupper() and ln.isupper() and len(prev) + len(ln) <= 60):
                collected.append(ln)
            break
    heading = " ".join(collected).strip(" :-_.")
    return _smart_title_case(heading)


def _extract_pdf_page_heading(path: Path, course_code: str = "", course_title: str = "") -> str:
    """Best-effort slide/chapter heading extraction from PDF pages 1-2 using optional pymupdf/pypdf."""
    pages_lines: list[list[str]] = []
    try:
        import pymupdf  # type: ignore

        with pymupdf.open(path) as doc:
            for idx in range(min(2, len(doc))):
                pages_lines.append(doc[idx].get_text("text").splitlines())
    except Exception:
        try:
            from pypdf import PdfReader  # type: ignore

            reader = PdfReader(str(path))
            for idx in range(min(2, len(reader.pages))):
                pages_lines.append((reader.pages[idx].extract_text() or "").splitlines())
        except Exception:
            return ""

    if not pages_lines:
        return ""
    p1_heading = _extract_heading_from_page_lines(pages_lines[0], course_code=course_code, course_title=course_title)
    p2_heading = (
        _extract_heading_from_page_lines(pages_lines[1], course_code=course_code, course_title=course_title)
        if len(pages_lines) > 1
        else ""
    )
    # If Page 1 looks like a generic course cover (many cover slides repeat the course name),
    # prefer Page 2's actual lecture heading when present.
    if len(pages_lines) > 1 and p2_heading:
        p1_non_empty = [ln.strip() for ln in pages_lines[0] if ln.strip()]
        p1_is_cover = (
            not p1_heading
            or len(p1_non_empty) <= 5
            or any(re.search(r"\b[A-Z]{2,5}\s*\d{3,5}\b", ln) for ln in p1_non_empty)
        )
        if p1_is_cover:
            return p2_heading
    return p1_heading or p2_heading


def extract_pdf_outline(path: Path, max_entries: int = 20) -> list[tuple[int, str, int]]:
    """Return deduplicated (level, title, page_num) bookmarks for long/chapter PDFs using optional pymupdf."""
    if path.suffix.lower() != ".pdf" or not path.is_file():
        return []
    try:
        import pymupdf  # type: ignore

        with pymupdf.open(path) as doc:
            if len(doc) < 15:
                return []
            raw_toc = doc.get_toc() or []
    except Exception:
        return []

    seen: set[str] = set()
    entries: list[tuple[int, str, int]] = []
    for row in raw_toc:
        if not isinstance(row, (list, tuple)) or len(row) < 3:
            continue
        lvl, raw_title, page_num = int(row[0]), str(row[1] or "").strip(), int(row[2])
        if lvl > 2 or not raw_title or _COVER_BOILERPLATE_RE.search(raw_title):
            continue
        clean_title = _smart_title_case(raw_title)
        key = clean_title.lower()
        if key in seen:
            continue
        seen.add(key)
        entries.append((lvl, clean_title, page_num))
        if len(entries) >= max_entries:
            break
    return entries


def _extract_pdf_title(path: Path, course_code: str = "", course_title: str = "") -> str:
    """Scan PDF metadata /Title first, then fall back to Page 1/2 slide heading extraction."""
    raw = path.read_bytes()[:262144]
    match = re.search(rb"/Title\s*\(([^()\\]{1,200}(?:\\.[^()\\]{0,200})*)\)", raw)
    if match:
        val = match.group(1)
        if val.startswith(b"\xfe\xff"):
            meta_title = val[2:].decode("utf-16-be", errors="ignore").strip()
        else:
            decoded = val.decode("latin-1", errors="ignore")
            meta_title = decoded.replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\").strip()
        if (
            meta_title
            and not _GENERIC_PDF_META_RE.match(meta_title)
            and not _is_boilerplate_heading_line(meta_title, course_code=course_code, course_title=course_title)
            and meta_title.lower() != path.stem.lower()
        ):
            return _smart_title_case(meta_title)
    return _extract_pdf_page_heading(path, course_code=course_code, course_title=course_title)


def sniff_document_title(path: Path, course_code: str = "", course_title: str = "") -> str:
    """Extract an embedded document title from .docx, .pptx, or .pdf safely."""
    ext = path.suffix.lower()
    try:
        if ext == ".docx":
            return _extract_docx_title(path)
        if ext == ".pptx":
            return _extract_pptx_title(path)
        if ext == ".pdf":
            return _extract_pdf_title(path, course_code=course_code, course_title=course_title)
    except Exception:
        return ""
    return ""


CLASSIFICATION_RULES: list[tuple[str, tuple[str, ...]]] = [
    (
        "00-Course-Info",
        (
            r"\bsyllabus\b",
            r"\bcourse[\s_-]*outline\b",
            r"\bcourse[\s_-]*info(?:rmation)?\b",
            r"\btable[\s_-]*of[\s_-]*contents\b",
            r"\bcourse[\s_-]*calendar\b",
            r"\boffice[\s_-]*hours\b",
            r"\bgrading\b",
            r"\bschedule\b",
            r"\bintroduction\b",
            r"\boutline\b",
        ),
    ),
    (
        "05-Review",
        (
            r"\breview\b",
            r"\bmidterm\b",
            r"\bfinal[\s_-]*exam\b",
            r"\bpractice[\s_-]*exam\b",
            r"\bsample[\s_-]*exam\b",
            r"\bpast[\s_-]*exam\b",
            r"\bmock[\s_-]*exam\b",
            r"\bstudy[\s_-]*guide\b",
            r"\bformula[\s_-]*sheet\b",
            r"\bcheat[\s_-]*sheet\b",
            r"\brecap\b",
        ),
    ),
    (
        "03-Assignments-Projects",
        (
            r"\bassignment\b",
            r"\bhomework\b",
            r"\bproblem[\s_-]*set\b",
            r"\bpset\b",
            r"\bproject\b",
            r"\bdeliverable\b",
            r"\bproposal\b",
            r"\bmilestone\b",
            r"\bcase[\s_-]*study\b",
            r"\bpresentation\b",
            r"\brubric\b",
            r"\bhw[\s_-]*\d+\b",
            r"\ba\d+\b",
        ),
    ),
    (
        "02-Tutorials-Labs",
        (
            r"\btutorial\b",
            r"\blab(?:oratory)?\b",
            r"\bworkshop\b",
            r"\brecitation\b",
            r"\bworksheet\b",
            r"\bpracticum\b",
            r"\btut[\s_-]*\d*\b",
            r"\bt\d+\b",
        ),
    ),
    (
        "01-Lectures",
        (
            r"\blecture\b",
            r"\blesson[\s_-]*\d*\b",
            r"\bchalkboard\b",
            r"\bworkboard\b",
            r"\bwhiteboard\b",
            r"\bblackboard\b",
            r"\bin[\s_-]*class\b",
            r"\bclass[\s_-]*notes?\b",
            r"\bworked[\s_-]*example\b",
            r"\bsolved[\s_-]*example\b",
            r"\bhandout\b",
            r"\bslides\b",
            r"\bslide[\s_-]*deck\b",
            r"\blec[\s_-]*\d*\b",
            r"\bl\d+\b",
        ),
    ),
    (
        "04-Readings-References",
        (
            r"\breading\b",
            r"\bpaper\b",
            r"\barticle\b",
            r"\btextbook\b",
            r"\breference\b",
            r"\bhandbook\b",
            r"\bmanual\b",
            r"\bdatasheet\b",
            r"\bspecification\b",
            r"\bbibliography\b",
        ),
    ),
    (
        "01-Lectures",
        (
            r"\bchapter[\s_-]*\d+\b",
            r"\bch[\s_-]*\d+\b",
            r"\bweek[\s_-]*\d+\b",
            r"\bmodule[\s_-]*\d+\b",
            r"\bunit[\s_-]*\d+\b",
            r"\bsession[\s_-]*\d+\b",
            r"\bclass[\s_-]*\d+\b",
        ),
    ),
    (
        "04-Readings-References",
        (
            r"\bchapter\b",
        ),
    ),
    (
        "02-Tutorials-Labs",
        (
            r"\bprogramming\b",
            r"\bvba\b",
            r"\bscript\b",
            r"\bdataset\b",
            r"\bsimulation\b",
            r"\bexercise\b",
            r"\bexample[\s_-]*\d*\b",
            r"\btemplate\b",
            r"\bstarter\b",
        ),
    ),
]

_EXTENSION_CATEGORY_FALLBACK: dict[str, str] = {
    ".pptx": "01-Lectures",
    ".ppt": "01-Lectures",
    ".key": "01-Lectures",
    ".bas": "02-Tutorials-Labs",
    ".oxt": "02-Tutorials-Labs",
    ".py": "02-Tutorials-Labs",
    ".m": "02-Tutorials-Labs",
    ".ipynb": "02-Tutorials-Labs",
    ".gsz": "02-Tutorials-Labs",
    ".dxf": "02-Tutorials-Labs",
    ".dwg": "02-Tutorials-Labs",
    ".csv": "02-Tutorials-Labs",
    ".tsv": "02-Tutorials-Labs",
    ".dat": "02-Tutorials-Labs",
    ".mat": "02-Tutorials-Labs",
    ".r": "02-Tutorials-Labs",
    ".sql": "02-Tutorials-Labs",
}


def classify_material(
    module_title: str,
    topic_title: str,
    extracted_doc_title: str,
    original_filename: str,
) -> str:
    """Classify a course file into a standard study directory using priority rules."""
    stem_words = Path(original_filename).stem if original_filename else ""
    combined = " | ".join(
        part for part in (topic_title, extracted_doc_title, stem_words, module_title) if part
    ).lower()
    combined = re.sub(r"[._-]+", " ", combined)
    for category, patterns in CLASSIFICATION_RULES:
        for pat in patterns:
            if re.search(pat, combined):
                return category
    ext = Path(original_filename).suffix.lower() if original_filename else ""
    if ext in _EXTENSION_CATEGORY_FALLBACK:
        return _EXTENSION_CATEGORY_FALLBACK[ext]
    return "99-Unsorted"


_ISO_DATE_RE = re.compile(r"\b((?:19|20)\d{2})[\s._-](0?[1-9]|1[0-2])[\s._-](0?[1-9]|[12]\d|3[01])\b")
_CHAPTER_NUM_RE = re.compile(r"\b(?:chapter|ch)[\s._-]*0*(\d{1,2})\b", flags=re.IGNORECASE)
_YEAR_RE = re.compile(r"\b((?:19|20)\d{2})\b")
_COMPANION_KEYWORD_RE = re.compile(
    r"\b(?:chalkboard|workboard|whiteboard|blackboard|worked[\s._-]*example|solved[\s._-]*example|"
    r"example[\s._-]*\d*|solution|dataset|programming|vba|script|template|starter|handout)\b",
    flags=re.IGNORECASE,
)
_ANCHOR_DECK_EXTS = {".pdf", ".pptx", ".ppt", ".key", ".docx"}


def _extract_chapter_number(
    topic_title: str, extracted_doc_title: str, original_filename: str, module_title: str
) -> int | None:
    for candidate in (topic_title, original_filename, extracted_doc_title, module_title):
        norm = re.sub(r"[._-]+", " ", candidate or "")
        m = _CHAPTER_NUM_RE.search(norm)
        if m:
            return int(m.group(1))
    return None


def _is_lecture_or_chapter_anchor(
    category: str,
    topic_title: str,
    extracted_doc_title: str,
    original_filename: str,
    module_title: str,
) -> str | None:
    """Return anchor tag like 'L04' or 'CH03' if this file is a primary lecture/chapter deck."""
    if category != "01-Lectures":
        return None
    ext = Path(original_filename).suffix.lower() if original_filename else ""
    if ext not in _ANCHOR_DECK_EXTS:
        return None
    combined = f"{topic_title} {original_filename}".lower()
    if _COMPANION_KEYWORD_RE.search(combined):
        return None
    ch_num = _extract_chapter_number(topic_title, extracted_doc_title, original_filename, module_title)
    if ch_num is not None:
        return f"CH{ch_num:02d}"
    lec_num = _extract_sequence_number(category, topic_title, extracted_doc_title, original_filename, module_title)
    if lec_num is not None:
        return f"L{lec_num:02d}"
    return None


def _is_companion_candidate(
    category: str,
    topic_title: str,
    extracted_doc_title: str,
    original_filename: str,
    module_title: str,
) -> bool:
    """Return True if this file should sub-attach under the active lecture/chapter anchor."""
    if category not in {"01-Lectures", "02-Tutorials-Labs"}:
        return False
    # Never hijack explicitly numbered tutorials/labs/lectures/chapters
    if _is_lecture_or_chapter_anchor(category, topic_title, extracted_doc_title, original_filename, module_title):
        return False
    combined = re.sub(r"[._-]+", " ", f"{topic_title} {original_filename}").lower()
    if re.search(r"\b(?:tutorial|tut|lab(?:oratory)?|workshop)\s*0*\d+\b", combined):
        return False
    if category == "01-Lectures":
        return True
    # In 02-Tutorials-Labs, attach unnumbered code/model/dataset/example files when inside a lecture sequence
    ext = Path(original_filename).suffix.lower() if original_filename else ""
    return bool(_COMPANION_KEYWORD_RE.search(combined) or ext in _EXTENSION_CATEGORY_FALLBACK)


def _companion_stem_key(original_filename: str, topic_title: str) -> str:
    """Normalize a companion stem so .ods/.xlsx or .csv/.dxf/.gsz pairs share one sub-number."""
    raw = Path(original_filename).stem if original_filename else topic_title
    raw = re.sub(r"^[A-Za-z]{2,5}[\s._-]*\d{3,5}[A-Za-z]?[\s._-]+", "", raw).strip()
    return re.sub(r"[^a-z0-9]+", "", raw.lower())


def _is_generic_or_cryptic_title(cleaned_title: str) -> bool:
    """Return True if the stripped filename/topic title is just a year, code, or ALL-CAPS abbreviation (e.g. FDM)."""
    s = re.sub(r"\b(?:19|20)\d{2}\b", "", cleaned_title or "")
    s = re.sub(r"[^A-Za-z0-9]+", " ", s).strip()
    if not s or s.isdigit():
        return True
    if " " not in s and len(s) <= 5 and s.isupper():
        return True
    return False


def _extract_sequence_number(
    category: str,
    topic_title: str,
    extracted_doc_title: str,
    original_filename: str,
    module_title: str,
) -> int | None:
    """Extract a category-relevant number (e.g. Lecture 3 -> 3, Tutorial 5 -> 5)."""
    prefix = CATEGORY_PREFIX.get(category, "U")
    specific_patterns: dict[str, list[str]] = {
        "L": [r"\b(?:lecture|lesson|lec|l|week|module|session|chapter|ch)\s*0*(\d{1,3})\b"],
        "T": [r"\b(?:tutorial|tut|lab|t|workshop)\s*0*(\d{1,3})\b"],
        "A": [r"\b(?:assignment|homework|hw|pset|project|a)\s*0*(\d{1,3})\b"],
        "R": [r"\b(?:reading|chapter|ch|r)\s*0*(\d{1,3})\b"],
        "REV": [r"\b(?:review|midterm|rev)\s*0*(\d{1,3})\b"],
        "INFO": [r"\b(?:info)\s*0*(\d{1,3})\b"],
    }
    for candidate in (topic_title, original_filename, extracted_doc_title, module_title):
        norm = re.sub(r"[._-]+", " ", candidate or "")
        for pat in specific_patterns.get(prefix, []):
            m = re.search(pat, norm, flags=re.IGNORECASE)
            if m:
                return int(m.group(1))
    # Strip ISO dates, 4-digit years, and course codes before fallback number extraction
    scrubbed = _ISO_DATE_RE.sub(" ", topic_title or "")
    scrubbed = re.sub(r"\b[A-Za-z]{2,5}[\s._-]*\d{3,5}[A-Za-z]?\b", " ", scrubbed)
    scrubbed = re.sub(r"\b(?:19|20)\d{2}\b", " ", scrubbed)
    m_num = re.search(r"\b0*(\d{1,2})\b", re.sub(r"[._-]+", " ", scrubbed))
    if m_num:
        return int(m_num.group(1))
    return None


def build_clean_filename(
    category: str,
    topic_title: str,
    extracted_doc_title: str,
    original_filename: str,
    module_title: str,
    *,
    parent_anchor: str = "",
    sub_index: int | None = None,
) -> str:
    """Build a deterministic prefixed Windows-safe filename like L04_Finite-Difference-Method-2025.pdf."""
    prefix = CATEGORY_PREFIX.get(category, "U")
    ext = Path(original_filename).suffix.lower() or ""
    ext = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "", ext)

    is_chapter = False
    num: int | None = None
    if not parent_anchor:
        if category == "01-Lectures":
            ch_num = _extract_chapter_number(topic_title, extracted_doc_title, original_filename, module_title)
            if ch_num is not None:
                is_chapter = True
                num = ch_num
        if num is None:
            num = _extract_sequence_number(
                category, topic_title, extracted_doc_title, original_filename, module_title
            )

    raw_base = topic_title.strip() or extracted_doc_title.strip() or Path(original_filename).stem
    base_title = raw_base

    # Detect ISO date (e.g. 2026-09-23)
    iso_date_tag = ""
    dm = _ISO_DATE_RE.search(base_title) or _ISO_DATE_RE.search(original_filename or "")
    if dm:
        iso_date_tag = f"{dm.group(1)}-{int(dm.group(2)):02d}-{int(dm.group(3)):02d}"
        base_title = _ISO_DATE_RE.sub(" ", base_title)

    # Preserve standalone 4-digit year (e.g. 2025) if we upgrade a cryptic title to extracted_doc_title
    year_match = _YEAR_RE.search(re.sub(r"[._-]+", " ", raw_base)) or _YEAR_RE.search(
        re.sub(r"[._-]+", " ", original_filename or "")
    )
    year_tag = year_match.group(1) if (year_match and not iso_date_tag) else ""

    # Strip redundant leading course code (e.g. "ENG2040.Chalkboard" -> "Chalkboard") when other words remain
    no_code = re.sub(r"^[A-Za-z]{2,5}[\s._-]*\d{3,5}[A-Za-z]?[\s._-]+", "", base_title).strip()
    if no_code:
        base_title = no_code

    # Replace internal dots with spaces so "ENG2040.Chalkboard.2026-09-23" becomes clean hyphenated words
    base_title = re.sub(r"\.+", " ", base_title).strip()

    # Strip redundant leading category label + number without eating normal words like Activity or AI
    cleaned_title = re.sub(
        r"^(?:(?:lecture|lesson|lec|chapter|ch|tutorial|tut|lab|assignment|homework|hw|reading|review|week|module)(?=$|[\s._:\-\d])"
        r"|(?:l|t|a|r|rev)(?=[\s._-]*\d|[\s._-]*[:\-_.]))"
        r"(?:[\s._-]*0*\d{1,3})?[\s:.\-_]*",
        "",
        base_title,
        flags=re.IGNORECASE,
    ).strip()

    # Upgrade cryptic/generic titles (like "Lesson_02_2025" or "Lesson_04_FDM.2025") with the inside-file title
    if extracted_doc_title.strip() and not parent_anchor and _is_generic_or_cryptic_title(cleaned_title):
        doc_clean = re.sub(r"\.+", " ", extracted_doc_title.strip()).strip()
        if year_tag and year_tag not in doc_clean:
            cleaned_title = f"{doc_clean} {year_tag}"
        else:
            cleaned_title = doc_clean

    if not cleaned_title:
        cleaned_title = base_title

    if parent_anchor and sub_index is not None:
        tag = f"{parent_anchor}-{sub_index}"
        if iso_date_tag and iso_date_tag not in cleaned_title:
            cleaned_title = f"{cleaned_title} {iso_date_tag}"
    elif is_chapter and num is not None:
        tag = f"CH{num:02d}"
    elif num is not None:
        tag = f"{prefix}{num:02d}"
    elif iso_date_tag:
        tag = f"{prefix}_{iso_date_tag}"
    else:
        tag = prefix

    stem_slug = sanitize_windows_segment(cleaned_title, fallback="material")
    return sanitize_windows_filename(f"{tag}_{stem_slug}{ext}")


def _resolve_collision(
    dest_dir: Path,
    filename: str,
    reserved_paths: dict[Path, str],
    topic_id: str,
    own_prev_path: Path | None = None,
) -> Path:
    """Resolve filename collisions using -2, -3 suffixes while allowing in-place updates."""
    candidate = dest_dir / filename
    owner = reserved_paths.get(candidate)
    if (owner is None or owner == topic_id) and (
        not candidate.exists() or candidate == own_prev_path
    ):
        return candidate
    p = Path(filename)
    stem, ext = p.stem, p.suffix
    idx = 2
    while True:
        alt = dest_dir / f"{stem}-{idx}{ext}"
        alt_owner = reserved_paths.get(alt)
        if (alt_owner is None or alt_owner == topic_id) and (
            not alt.exists() or alt == own_prev_path
        ):
            return alt
        idx += 1


def _resolve_target_path(
    course_dir: Path,
    prev: dict[str, Any],
    sha: str,
    dest_dir: Path,
    filename: str,
    reserved_paths: dict[Path, str],
    tid: str,
    default_category: str,
) -> tuple[str, Path, str]:
    """Resolve existing locked/unchanged destination or allocate a collision-safe target path."""
    prev_rel = str(prev.get("local_path") or "")
    if prev.get("locked") and prev_rel:
        return prev_rel, course_dir / prev_rel, str(prev.get("category") or default_category)
    if prev.get("sha256") == sha and prev_rel and (course_dir / prev_rel).exists():
        return prev_rel, course_dir / prev_rel, str(prev.get("category") or default_category)
    own_prev = (course_dir / prev_rel) if prev_rel else None
    dest_path = _resolve_collision(dest_dir, filename, reserved_paths, tid, own_prev)
    return dest_path.relative_to(course_dir).as_posix(), dest_path, default_category


def _is_video_topic(topic: dict[str, Any]) -> bool:
    if str(topic.get("type_identifier") or "").strip().lower() == "contentservice":
        return True
    for candidate in (topic.get("filename", ""), urlparse(topic.get("url", "")).path):
        if candidate and Path(unquote(candidate)).suffix.lower() in VIDEO_EXTENSIONS:
            return True
    return False


def screen_toc(course_dir: Path, toc_data: Any, include_videos: bool = False) -> dict[str, Any]:
    """Screen 1: pre-download TOC gate categorizing topics before browser downloads."""
    _, manifest = load_course_state(course_dir)
    existing = manifest.get("items", {})
    topics = _flatten_toc(toc_data)

    counts = {
        "total_topics": len(topics),
        "eligible_docs": 0,
        "inline_html": 0,
        "skip_cached": 0,
        "video_bookmarked": 0,
        "external_links": 0,
        "excluded_assessment": 0,
    }
    plan_items: list[dict[str, str]] = []

    for t in topics:
        tid = t["topic_id"]
        t_type = t["type_identifier"]
        t_url = t["url"]
        prev = existing.get(tid, {})

        if _is_excluded_assessment(t_type, t_url, t.get("activity_type"), t.get("title", "")):
            action = "excluded_assessment"
        elif t.get("inline_html"):
            action = "inline_html"
        elif (
            prev.get("status") in {"downloaded", "extracted_html"}
            and prev.get("local_path")
            and (course_dir / prev["local_path"]).is_file()
        ):
            action = "skip_cached"
        elif _is_video_topic(t) and not include_videos:
            action = "video_bookmarked"
        elif _is_external_url(t_url, t_type):
            action = "external_links"
        else:
            action = "eligible_docs"

        counts[action] += 1
        plan_items.append({"topic_id": tid, "title": t["title"], "action": action, "url": t_url})

    return {"counts": counts, "items": plan_items}


def generate_course_index_and_summaries(course_dir: Path, config: dict[str, Any], manifest: dict[str, Any]) -> None:
    """Screen 3 recall output: write COURSE_INDEX.md and notes/summaries/<module>.md."""
    code = config.get("course_code", course_dir.name)
    title = config.get("course_title", code)
    items = list(manifest.get("items", {}).values())
    by_module: dict[str, list[dict[str, Any]]] = {}
    for it in items:
        mod = str(it.get("module_path") or "Course Content")
        by_module.setdefault(mod, []).append(it)

    summaries_dir = course_dir / "notes" / "summaries"
    summaries_dir.mkdir(parents=True, exist_ok=True)

    index_lines = [
        f"# {code}: {title}",
        "",
        f"Updated: {manifest.get('updated_at', '')}",
        f"Total Topics: {len(items)}",
        "",
        "## Quick Module Map",
        "",
    ]

    for mod_name, mod_items in by_module.items():
        mod_slug = slugify(mod_name.split(" / ")[-1], fallback="module")
        summary_rel = f"notes/summaries/{mod_slug}.md"
        index_lines.append(f"### {mod_name}")
        index_lines.append(f"- Summary: [{summary_rel}]({summary_rel})")

        sum_lines = [f"# {mod_name}", "", f"Course: {code} ({title})", "", "## Topics and Files", ""]
        for it in mod_items:
            st = it.get("status", "")
            lp = str(it.get("local_path") or "")
            t_title = it.get("title", it.get("topic_id", ""))
            if st == "excluded_assessment":
                sum_lines.append(f"- `{t_title}`: excluded assessment (untouched)")
                index_lines.append(f"- `{t_title}` (`excluded_assessment`)")
                continue
            link_part = f" -> [{lp}](../../{lp})" if lp else f" ({st})"
            sum_lines.append(f"- **{t_title}** [{st}]{link_part}")
            index_lines.append(f"- **{t_title}** (`{st}`){f' -> `{lp}`' if lp else ''}")

            if st == "downloaded" and lp and lp.lower().endswith(".pdf") and (course_dir / lp).is_file():
                outline = extract_pdf_outline(course_dir / lp, max_entries=16)
                if outline:
                    for lvl, sec_title, page_num in outline:
                        indent = "  " if lvl <= 1 else "    "
                        index_lines.append(f"{indent}- p.{page_num}: {sec_title}")
                        sum_lines.append(f"{indent}- p.{page_num}: {sec_title}")

            if st == "extracted_html" and lp and (course_dir / lp).is_file():
                raw_md = (course_dir / lp).read_text(encoding="utf-8", errors="replace")
                body = re.sub(r"^---[\s\S]*?---\s*", "", raw_md).strip()
                excerpt = [ln for ln in body.splitlines() if ln.strip()][:8]
                if excerpt:
                    sum_lines.extend(["", "  Excerpt:", *[f"  > {ln[:180]}" for ln in excerpt], ""])

        (course_dir / summary_rel).write_text("\n".join(sum_lines).rstrip() + "\n", encoding="utf-8")
        index_lines.append("")

    (course_dir / "COURSE_INDEX.md").write_text("\n".join(index_lines).rstrip() + "\n", encoding="utf-8")


def _ics_utc_stamp(raw_iso: str) -> str | None:
    cleaned = raw_iso.strip()
    if not cleaned:
        return None
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    except ValueError:
        return None


def export_deadlines(
    course_dir: Path,
    config: dict[str, Any],
    topics: list[dict[str, Any]],
    extra_events: list[dict[str, Any]] | None = None,
) -> int:
    """Write DEADLINES.md and pure-stdlib course.ics for non-empty due dates."""
    code = config.get("course_code", course_dir.name)
    entries: list[tuple[str, str, str, str]] = []
    for t in topics:
        is_assess = _is_excluded_assessment(
            t.get("type_identifier", ""), t.get("url", ""), t.get("activity_type"), t.get("title", "")
        )
        due = str(t.get("due_date") or "").strip()
        if due:
            raw_title = str(t.get("title", "Item"))
            label = f"{raw_title} [Assessment]" if is_assess else raw_title
            entries.append((due, label, t.get("module_path", ""), f"topic-{t.get('topic_id')}"))
    for idx, ev in enumerate(extra_events or [], start=1):
        due = str(ev.get("DueDate") or ev.get("EndDate") or ev.get("due_date") or "").strip()
        if due:
            entries.append((due, str(ev.get("Title") or ev.get("title") or f"Deadline {idx}"), "Course Calendar", f"ev-{idx}"))

    md_lines = [f"# {code} Deadlines", ""]
    if not entries:
        md_lines.append("No due dates found in synced course metadata.")
    else:
        md_lines.extend(["| Due Date | Item | Module |", "| --- | --- | --- |"])
        for due, title, mod, _ in sorted(entries):
            md_lines.append(f"| {due} | {title} | {mod} |")
    (course_dir / "DEADLINES.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    if entries:
        ics_lines = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:-//Pyranpu//brightspace-study-sync//{code}//EN"]
        now_stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        for due, title, mod, uid in entries:
            stamp = _ics_utc_stamp(due)
            if not stamp:
                continue
            safe_title = f"{code}: {title}".replace("\n", " ").replace(",", "\\,")
            safe_mod = mod.replace("\n", " ").replace(",", "\\,")
            ics_lines.extend(
                [
                    "BEGIN:VEVENT",
                    f"UID:{code}-{uid}@brightspace-study-sync",
                    f"DTSTAMP:{now_stamp}",
                    f"DTSTART:{stamp}",
                    f"DTEND:{stamp}",
                    f"SUMMARY:{safe_title}",
                    f"DESCRIPTION:{safe_mod}",
                    "END:VEVENT",
                ]
            )
        ics_lines.append("END:VCALENDAR")
        (course_dir / "course.ics").write_text("\r\n".join(ics_lines) + "\r\n", encoding="utf-8")
    return len(entries)


def _ingest_html_item(
    course_dir: Path,
    topic: dict[str, Any],
    prev: dict[str, Any],
    raw_html: str,
    orig_html_name: str,
    now: str,
    reserved_paths: dict[Path, str],
    dry_run: bool,
) -> tuple[dict[str, Any], bool, str]:
    """Convert HTML content to Markdown under pages/ and build its manifest record."""
    tid = topic["topic_id"]
    t_type = topic["type_identifier"]
    t_url = topic["url"]
    mod_path = topic["module_path"]
    mod_title = mod_path.split(" / ")[-1]
    prev_locked = bool(prev.get("locked", False))

    md_body = html_to_markdown(raw_html)
    frontmatter = "\n".join(
        [
            "---",
            f"title: {_yaml_quote(topic['title'])}",
            f"module: {_yaml_quote(mod_path)}",
            f"topic_id: {_yaml_quote(tid)}",
            f"source_url: {_yaml_quote(t_url)}",
            f"synced_at: {_yaml_quote(now)}",
            "---",
            "",
        ]
    )
    md_bytes = (frontmatter + md_body).encode("utf-8")
    sha = compute_sha256_bytes(md_bytes)

    mod_slug = slugify(mod_title, fallback="module")
    base_md = "index.md" if t_type == "ModuleDescription" else f"{slugify(topic['title'], fallback=f'topic-{tid}')}.md"
    rel_path, dest_path, cat = _resolve_target_path(
        course_dir, prev, sha, course_dir / "pages" / mod_slug, base_md, reserved_paths, tid, "pages"
    )
    reserved_paths[dest_path] = tid
    if not dry_run and (prev.get("sha256") != sha or not dest_path.exists()):
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        dest_path.write_bytes(md_bytes)
    changed = prev.get("sha256") != sha

    record = {
        "topic_id": tid,
        "module_path": mod_path,
        "title": topic["title"],
        "type_identifier": t_type or "Html",
        "status": "extracted_html",
        "category": cat,
        "original_filename": orig_html_name,
        "local_path": rel_path,
        "source_url": t_url,
        "sha256": sha,
        "last_modified": topic["last_modified"],
        "due_date": topic.get("due_date") or prev.get("due_date") or None,
        "synced_at": now,
        "locked": prev_locked,
        "active_for_query": prev.get("active_for_query", True),
        "is_primary_source": True,
        "drive_file_id": prev.get("drive_file_id"),
        "drive_synced_sha256": prev.get("drive_synced_sha256"),
        "notebooklm_synced_sha256": prev.get("notebooklm_synced_sha256"),
        "notebooklm_source_id": prev.get("notebooklm_source_id"),
        "notion_page_id": prev.get("notion_page_id"),
        "notion_synced_sha256": prev.get("notion_synced_sha256"),
        "notes": "",
    }
    return record, changed, rel_path


def _parse_brightspace_toc_html_order(from_dir: Path) -> list[str]:
    """Extract ordered relative hrefs from Brightspace's exported Table of Contents.html."""
    toc_html = next(
        (p for p in from_dir.rglob("*.html") if p.name.lower() == "table of contents.html"),
        None,
    )
    if toc_html is None:
        return []
    try:
        raw = toc_html.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    order: list[str] = []
    for m in re.finditer(r'href\s*=\s*["\']([^"\']+)["\']', raw, flags=re.IGNORECASE):
        href = unquote(m.group(1)).strip()
        if not href or href.startswith(("http://", "https://", "mailto:", "#")):
            continue
        order.append(href.replace("\\", "/").lstrip("./"))
    return order


def _synthesize_toc_from_dir(from_dir: Path) -> dict[str, Any]:
    """Build a synthetic D2L-style TOC structure from an unzipped TOC directory."""
    html_order = _parse_brightspace_toc_html_order(from_dir)
    order_rank = {href.lower(): idx for idx, href in enumerate(html_order)}

    def _sort_key(item: Path) -> tuple[int, int, str]:
        rel_posix = item.relative_to(from_dir).as_posix().lower()
        name_low = item.name.lower()
        if rel_posix in order_rank:
            return (0, order_rank[rel_posix], rel_posix)
        if name_low in order_rank:
            return (0, order_rank[name_low], rel_posix)
        return (1, 0, rel_posix)

    modules_map: dict[str, list[dict[str, Any]]] = {}
    for p in sorted(from_dir.rglob("*"), key=_sort_key):
        if not p.is_file():
            continue
        rel = p.relative_to(from_dir)
        if any(part.startswith(".") for part in rel.parts):
            continue
        mod_path = " / ".join(rel.parent.parts) if rel.parent.parts else "Course Content"
        rel_posix = rel.as_posix()
        tid = f"zip-{hashlib.sha256(rel_posix.encode('utf-8')).hexdigest()[:12]}"
        last_mod = datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc).isoformat()
        modules_map.setdefault(mod_path, []).append(
            {
                "TopicId": tid,
                "Title": p.stem.replace("_", " ").strip() or p.name,
                "TypeIdentifier": "File",
                "filename": p.name,
                "Url": "",
                "LastModifiedDate": last_mod,
            }
        )
    modules = [
        {"ModuleId": f"zipmod-{idx}", "Title": mod_title, "Topics": topics}
        for idx, (mod_title, topics) in enumerate(modules_map.items(), start=1)
    ]
    return {"Modules": modules}


def cmd_ingest(args: argparse.Namespace) -> int:
    """Ingest Brightspace TOC JSON (or unzipped TOC directory) plus downloaded/HTML files into the workspace."""
    course_dir = Path(args.course_dir)
    config, manifest = load_course_state(course_dir)
    toc_arg = str(getattr(args, "toc", "") or "").strip()
    from_dir_arg = str(getattr(args, "from_dir", "") or "").strip()
    if not toc_arg and not from_dir_arg:
        print("Either --toc or --from-dir must be provided.", file=sys.stderr)
        return 1

    if toc_arg:
        with Path(toc_arg).open("r", encoding="utf-8") as fh:
            toc_data = json.load(fh)
    else:
        from_dir = Path(from_dir_arg).expanduser().resolve()
        if not from_dir.is_dir():
            print(f"Directory not found: {from_dir}", file=sys.stderr)
            return 1
        toc_data = _synthesize_toc_from_dir(from_dir)

    include_videos = bool(getattr(args, "include_videos", False) or config.get("include_videos", False))
    downloads_arg = str(getattr(args, "downloads_dir", "") or "").strip()
    downloads_dir = Path(downloads_arg) if downloads_arg else (Path(from_dir_arg).expanduser().resolve() if from_dir_arg else None)
    html_dir = Path(args.html_dir) if args.html_dir else None
    download_candidates = _index_dir_files(downloads_dir)
    html_candidates = _index_dir_files(html_dir)

    used_downloads: set[Path] = set()
    used_htmls: set[Path] = set()
    reserved_paths: dict[Path, str] = {}

    existing_items: dict[str, dict[str, Any]] = manifest.get("items", {})
    for ex_tid, existing in existing_items.items():
        lp = existing.get("local_path")
        if lp:
            reserved_paths[course_dir / lp] = ex_tid

    topics = _flatten_toc(toc_data)
    new_items: dict[str, dict[str, Any]] = dict(existing_items)
    actions_preview: list[tuple[str, str, str, str]] = []
    primary_changed = False
    now = utc_now_iso()
    screen_counts = {
        "screen1_excluded_assessments": 0,
        "screen1_videos_bookmarked": 0,
        "screen2_integrity_failures": 0,
    }
    course_code_cfg = str(config.get("course_code") or course_dir.name)
    course_title_cfg = str(config.get("course_title") or "")
    active_anchor_by_mod: dict[str, str] = {}
    anchor_sub_map: dict[tuple[str, str], dict[str, int]] = {}

    for topic in topics:
        tid = topic["topic_id"]
        prev = existing_items.get(tid, {})
        prev_locked = bool(prev.get("locked", False))
        t_type = topic["type_identifier"]
        t_url = topic["url"]
        mod_path = topic["module_path"]
        mod_title = mod_path.split(" / ")[-1]

        # 1. Screen 1: Hard assessment exclusion
        if _is_excluded_assessment(t_type, t_url, topic.get("activity_type"), topic.get("title", "")):
            screen_counts["screen1_excluded_assessments"] += 1
            new_items[tid] = {
                "topic_id": tid,
                "module_path": mod_path,
                "title": topic["title"],
                "type_identifier": t_type or "Quiz",
                "status": "excluded_assessment",
                "category": "excluded",
                "original_filename": "",
                "local_path": "",
                "source_url": t_url,
                "sha256": "",
                "last_modified": topic["last_modified"],
                "due_date": topic.get("due_date") or prev.get("due_date") or None,
                "synced_at": now,
                "locked": prev_locked,
                "active_for_query": False,
                "is_primary_source": False,
                "drive_file_id": None,
                "drive_synced_sha256": None,
                "notebooklm_synced_sha256": None,
                "notebooklm_source_id": None,
                "notion_page_id": prev.get("notion_page_id"),
                "notion_synced_sha256": prev.get("notion_synced_sha256"),
                "notes": "Excluded graded or timed assessment.",
            }
            actions_preview.append((tid, "excluded_assessment", "-", "-"))
            continue

        # 2. Match HTML page in --html-dir or inline Module Description.Html
        matched_html = _match_topic_file(topic, html_candidates, used_htmls)
        inline_html = str(topic.get("inline_html") or "")
        if matched_html is not None or inline_html:
            if matched_html is not None:
                used_htmls.add(matched_html)
                raw_html = matched_html.read_text(encoding="utf-8", errors="replace")
                orig_html_name = matched_html.name
            else:
                raw_html = inline_html
                orig_html_name = f"{tid}.html"
            record, item_changed, rel_path = _ingest_html_item(
                course_dir, topic, prev, raw_html, orig_html_name, now, reserved_paths, bool(args.dry_run)
            )
            if item_changed:
                primary_changed = True
            new_items[tid] = record
            actions_preview.append((tid, "extracted_html", orig_html_name, rel_path))
            continue

        # 3. Match downloaded binary/document file in --downloads-dir + Screen 2 integrity gate
        matched_dl = _match_topic_file(topic, download_candidates, used_downloads)
        if matched_dl is not None:
            used_downloads.add(matched_dl)
            valid_ok, valid_msg = validate_downloaded_file(matched_dl)
            if not valid_ok:
                screen_counts["screen2_integrity_failures"] += 1
                new_items[tid] = {
                    "topic_id": tid,
                    "module_path": mod_path,
                    "title": topic["title"],
                    "type_identifier": t_type or "File",
                    "status": "needs_manual_action",
                    "category": "99-Unsorted",
                    "original_filename": matched_dl.name,
                    "local_path": "",
                    "source_url": t_url,
                    "sha256": "",
                    "last_modified": topic["last_modified"],
                    "due_date": topic.get("due_date") or prev.get("due_date") or None,
                    "synced_at": now,
                    "locked": prev_locked,
                    "active_for_query": False,
                    "is_primary_source": False,
                    "drive_file_id": None,
                    "drive_synced_sha256": None,
                    "notebooklm_synced_sha256": None,
                    "notebooklm_source_id": None,
                    "notion_page_id": prev.get("notion_page_id"),
                    "notion_synced_sha256": prev.get("notion_synced_sha256"),
                    "notes": f"Screen 2 integrity failed: {valid_msg}",
                }
                actions_preview.append((tid, "screen2_rejected", matched_dl.name, valid_msg))
                continue

            if matched_dl.name.lower().endswith((".html.zip", ".htm.zip")) and not getattr(
                args, "keep_raw_html_zips", False
            ):
                extracted_html = _extract_html_from_zip(matched_dl)
                if extracted_html is not None:
                    record, item_changed, rel_path = _ingest_html_item(
                        course_dir,
                        topic,
                        prev,
                        extracted_html,
                        matched_dl.name,
                        now,
                        reserved_paths,
                        bool(args.dry_run),
                    )
                    if item_changed:
                        primary_changed = True
                    new_items[tid] = record
                    actions_preview.append((tid, "extracted_html_zip", matched_dl.name, rel_path))
                    continue

            sha = compute_sha256_file(matched_dl)
            doc_title = sniff_document_title(
                matched_dl, course_code=course_code_cfg, course_title=course_title_cfg
            )
            default_cat = classify_material(mod_path, topic["title"], doc_title, matched_dl.name)
            anchor_tag = _is_lecture_or_chapter_anchor(
                default_cat, topic["title"], doc_title, matched_dl.name, mod_title
            )
            parent_anchor = ""
            sub_idx: int | None = None
            if anchor_tag:
                active_anchor_by_mod[mod_path] = anchor_tag
                anchor_sub_map.setdefault((mod_path, anchor_tag), {})
            elif (
                mod_path in active_anchor_by_mod
                and _is_companion_candidate(default_cat, topic["title"], doc_title, matched_dl.name, mod_title)
            ):
                parent_anchor = active_anchor_by_mod[mod_path]
                default_cat = "01-Lectures"
                stem_map = anchor_sub_map.setdefault((mod_path, parent_anchor), {})
                stem_key = _companion_stem_key(matched_dl.name, topic["title"]) or matched_dl.name.lower()
                if stem_key not in stem_map:
                    stem_map[stem_key] = len(stem_map) + 1
                sub_idx = stem_map[stem_key]

            clean_name = build_clean_filename(
                default_cat,
                topic["title"],
                doc_title,
                matched_dl.name,
                mod_title,
                parent_anchor=parent_anchor,
                sub_index=sub_idx,
            )
            rel_path, dest_path, cat = _resolve_target_path(
                course_dir, prev, sha, course_dir / "sources" / default_cat, clean_name, reserved_paths, tid, default_cat
            )
            reserved_paths[dest_path] = tid
            if not args.dry_run and (prev.get("sha256") != sha or not dest_path.exists()):
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(matched_dl, dest_path)
            if prev.get("sha256") != sha:
                primary_changed = True

            nlm_supported = Path(rel_path).suffix.lower() in NOTEBOOKLM_ALLOWED_EXTENSIONS
            default_active = bool(prev["active_for_query"]) if "active_for_query" in prev else nlm_supported
            if not nlm_supported:
                default_active = False

            new_items[tid] = {
                "topic_id": tid,
                "module_path": mod_path,
                "title": topic["title"],
                "type_identifier": t_type or "File",
                "status": "downloaded",
                "category": cat,
                "original_filename": matched_dl.name,
                "local_path": rel_path,
                "source_url": t_url,
                "sha256": sha,
                "last_modified": topic["last_modified"],
                "due_date": topic.get("due_date") or prev.get("due_date") or None,
                "synced_at": now,
                "locked": prev_locked,
                "active_for_query": default_active,
                "is_primary_source": True,
                "drive_file_id": prev.get("drive_file_id"),
                "drive_synced_sha256": prev.get("drive_synced_sha256"),
                "notebooklm_synced_sha256": prev.get("notebooklm_synced_sha256"),
                "notebooklm_source_id": prev.get("notebooklm_source_id"),
                "notion_page_id": prev.get("notion_page_id"),
                "notion_synced_sha256": prev.get("notion_synced_sha256"),
                "notes": f"Embedded title: {doc_title}" if doc_title else "",
            }
            actions_preview.append((tid, "downloaded", matched_dl.name, rel_path))
            continue

        # 4. Incremental re-sync preservation: keep already-synced files intact on disk
        prev_rel = str(prev.get("local_path") or "")
        if prev.get("status") in {"downloaded", "extracted_html"} and prev_rel and (course_dir / prev_rel).is_file():
            preserved = dict(prev)
            preserved["module_path"] = mod_path
            preserved["title"] = topic["title"]
            if topic.get("due_date"):
                preserved["due_date"] = topic.get("due_date")
            new_items[tid] = preserved
            actions_preview.append((tid, "preserved_cached", preserved.get("original_filename", "") or "-", prev_rel))
            continue

        # 5. External link stub OR Screen 1 bookmarked video
        is_vid_bookmark = _is_video_topic(topic) and not include_videos
        if _is_external_url(t_url, t_type) or is_vid_bookmark:
            if is_vid_bookmark:
                screen_counts["screen1_videos_bookmarked"] += 1
            stub_note = (
                "Video bookmarked by Screen 1 (pass --include-videos to download raw video)."
                if is_vid_bookmark
                else "External URL logged as Markdown stub."
            )
            stub_content = (
                f"---\n"
                f"title: {_yaml_quote(topic['title'])}\n"
                f"module: {_yaml_quote(mod_path)}\n"
                f"topic_id: {_yaml_quote(tid)}\n"
                f"source_url: {_yaml_quote(t_url)}\n"
                f"synced_at: {_yaml_quote(now)}\n"
                f"---\n\n"
                f"# {topic['title']}\n\n"
                f"Resource link: [{t_url or topic['title']}]({t_url})\n\n"
                f"Note: {stub_note}\n"
            )
            stub_bytes = stub_content.encode("utf-8")
            sha = compute_sha256_bytes(stub_bytes)
            link_slug = slugify(topic["title"], fallback=f"link-{tid}")
            rel_path, dest_path, _ = _resolve_target_path(
                course_dir, prev, sha, course_dir / "pages" / "links", f"{link_slug}.md", reserved_paths, tid, "pages"
            )
            reserved_paths[dest_path] = tid
            if not args.dry_run and (prev.get("sha256") != sha or not dest_path.exists()):
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                dest_path.write_bytes(stub_bytes)

            new_items[tid] = {
                "topic_id": tid,
                "module_path": mod_path,
                "title": topic["title"],
                "type_identifier": t_type or "Link",
                "status": "external_link_logged",
                "category": "pages",
                "original_filename": "",
                "local_path": rel_path,
                "source_url": t_url,
                "sha256": sha,
                "last_modified": topic["last_modified"],
                "due_date": topic.get("due_date") or prev.get("due_date") or None,
                "synced_at": now,
                "locked": prev_locked,
                "active_for_query": False,
                "is_primary_source": False,
                "drive_file_id": prev.get("drive_file_id"),
                "drive_synced_sha256": prev.get("drive_synced_sha256"),
                "notebooklm_synced_sha256": None,
                "notebooklm_source_id": None,
                "notion_page_id": prev.get("notion_page_id"),
                "notion_synced_sha256": prev.get("notion_synced_sha256"),
                "notes": stub_note,
            }
            actions_preview.append((tid, "external_link_logged", "-", rel_path))
            continue

        # 6. Missing file / DRM / LTI tool
        note = "LTI or external tool requires manual browser access." if "lti" in t_type.lower() else "Missing local file or requires manual download."
        new_items[tid] = {
            "topic_id": tid,
            "module_path": mod_path,
            "title": topic["title"],
            "type_identifier": t_type or "Unknown",
            "status": "needs_manual_action",
            "category": "99-Unsorted",
            "original_filename": topic.get("filename", ""),
            "local_path": "",
            "source_url": t_url,
            "sha256": "",
            "last_modified": topic["last_modified"],
            "due_date": topic.get("due_date") or prev.get("due_date") or None,
            "synced_at": now,
            "locked": prev_locked,
            "active_for_query": False,
            "is_primary_source": False,
            "drive_file_id": None,
            "drive_synced_sha256": None,
            "notebooklm_synced_sha256": None,
            "notebooklm_source_id": None,
            "notion_page_id": prev.get("notion_page_id"),
            "notion_synced_sha256": prev.get("notion_synced_sha256"),
            "notes": note,
        }
        actions_preview.append((tid, "needs_manual_action", topic.get("filename", "") or "-", "-"))

    if args.dry_run:
        print("DRY RUN - proposed ingest actions:")
        print(f"{'TOPIC_ID':<14} {'STATUS':<22} {'ORIGINAL':<32} {'TARGET'}")
        for tid, st, orig, dest in actions_preview:
            print(f"{tid:<14} {st:<22} {orig[:30]:<32} {dest}")
        return 0

    for old_tid, old_item in existing_items.items():
        if old_item.get("type_identifier") == "ModuleBundle":
            lp = str(old_item.get("local_path") or "")
            if lp and (course_dir / lp).is_file():
                new_items[old_tid] = dict(old_item)
            else:
                new_items.pop(old_tid, None)

    # Screen 3 audit summary
    unsorted_cnt = sum(1 for i in new_items.values() if i.get("status") == "downloaded" and i.get("category") == "99-Unsorted")
    nlm_active_cnt = sum(1 for i in new_items.values() if _is_notebooklm_eligible(i))
    manifest["screen_summary"] = {
        **screen_counts,
        "screen3_unsorted_count": unsorted_cnt,
        "screen3_nlm_eligible_count": nlm_active_cnt,
        "screen3_over_nlm_cap": nlm_active_cnt > RECOMMENDED_MAX_NLM_SOURCES,
        "passed_all_screens": screen_counts["screen2_integrity_failures"] == 0,
    }
    manifest["updated_at"] = now
    manifest["items"] = new_items
    save_json_atomic(course_dir / "manifest.json", manifest)

    if primary_changed and config.get("sync", {}).get("notebooklm", {}).get("enabled"):
        config.setdefault("sync", {}).setdefault("notebooklm", {})["sources_dirty_chat_reset_needed"] = True
        save_json_atomic(course_dir / "course_config.json", config)

    report_md = _build_sync_report(config.get("course_code", course_dir.name), manifest)
    (course_dir / "sync_report.md").write_text(report_md, encoding="utf-8")
    generate_course_index_and_summaries(course_dir, config, manifest)
    export_deadlines(course_dir, config, topics)
    print(f"Ingested {len(actions_preview)} topics into {course_dir}")
    return 0


_LTI_ASSESSMENT_DOMAINS = (
    "gradescope.com",
    "crowdmark.com",
    "digitaled.com",
    "mobius",
    "webwork",
    "pearsonmylab",
    "masteringengineering",
    "mheducation.com",
    "wileyplus.com",
)
_ASSESSMENT_KEYWORDS_RE = re.compile(
    r"\b(?:quiz|quizzes|exam|midterm|final\s+exam|test\s*\d*|assessment|survey|graded\s+submission)\b"
)
_LECTURE_MEDIA_RE = re.compile(r"\b(?:kaltura|mediaspace|lecture\s+recording|recording|echo360|panopto)\b")


def _is_excluded_assessment(
    type_identifier: str,
    url: str,
    activity_type: Any = None,
    title: str = "",
) -> bool:
    """Return True if a topic represents a quiz, exam, survey, or graded external LTI assessment."""
    if type_identifier.strip().lower() in EXCLUDED_TYPE_IDENTIFIERS:
        return True
    if activity_type == 4:
        return True
    low_url = url.lower()
    low_title = title.lower()
    if "/d2l/lms/quizzing/" in low_url or "/d2l/lms/survey/" in low_url:
        return True
    if re.search(r"[?&]type=(?:quiz|survey|exam)\b", low_url):
        return True
    if any(dom in low_url for dom in _LTI_ASSESSMENT_DOMAINS):
        return True
    is_lti = "/lti/" in low_url or type_identifier.strip().lower() in {"ltilink", "lti"}
    if is_lti and not _LECTURE_MEDIA_RE.search(f"{low_url} {low_title}"):
        if _ASSESSMENT_KEYWORDS_RE.search(f"{low_url} {low_title}"):
            return True
    return False


def _is_external_url(url: str, type_identifier: str) -> bool:
    """Return True if a topic points to an external HTTP(S) resource outside D2L."""
    low_url = url.strip().lower()
    if not (low_url.startswith("http://") or low_url.startswith("https://")):
        return False
    if "/d2l/" in low_url:
        return type_identifier.strip().lower() == "link" and "quicklink" not in low_url
    return True


def _flatten_toc(toc_data: Any) -> list[dict[str, Any]]:
    """Normalize raw D2L LE TOC JSON or DOM-fallback JSON into a flat topic list."""
    records: list[dict[str, Any]] = []
    seen_embedded: set[str] = set()

    def walk_module(mod: dict[str, Any], parent_path: str, mod_seq: str) -> None:
        mod_title = str(
            mod.get("Title") or mod.get("title") or mod.get("name") or "Course Content"
        ).strip()
        mod_path = f"{parent_path} / {mod_title}" if parent_path else mod_title
        mod_id = str(
            mod.get("ModuleId") or mod.get("module_id") or mod.get("Id") or mod.get("id") or mod_seq
        )
        mod_last_mod = str(mod.get("LastModifiedDate") or mod.get("last_modified") or "").strip()

        desc = mod.get("Description")
        desc_html = desc.get("Html", "").strip() if isinstance(desc, dict) else ""
        if desc_html:
            records.append(
                {
                    "topic_id": f"mod-{mod_id}",
                    "module_path": mod_path,
                    "title": mod_title,
                    "type_identifier": "ModuleDescription",
                    "activity_type": None,
                    "url": "",
                    "filename": "",
                    "last_modified": mod_last_mod,
                    "inline_html": desc_html,
                }
            )
            emb_urls = re.findall(
                r'href=["\']([^"\']*?/content/enforced/[^"\']+\.(?:pdf|docx|pptx|xlsx|txt|csv|zip))["\']',
                desc_html,
                flags=re.IGNORECASE,
            )
            for emb_idx, raw_href in enumerate(emb_urls, start=1):
                href = html.unescape(raw_href).strip()
                if href in seen_embedded:
                    continue
                seen_embedded.add(href)
                emb_name = unquote(Path(urlparse(href).path).name).strip()
                records.append(
                    {
                        "topic_id": f"emb-{mod_id}-{emb_idx}",
                        "module_path": mod_path,
                        "title": Path(emb_name).stem.strip() or f"{mod_title} Attachment {emb_idx}",
                        "type_identifier": "File",
                        "activity_type": None,
                        "url": href,
                        "filename": emb_name,
                        "last_modified": mod_last_mod,
                    }
                )

        topics = mod.get("Topics") or mod.get("topics") or []
        for idx, topic in enumerate(topics, start=1):
            tid = str(
                topic.get("TopicId")
                or topic.get("topic_id")
                or topic.get("Id")
                or topic.get("id")
                or f"topic-{len(records) + 1}"
            )
            t_title = str(topic.get("Title") or topic.get("title") or f"Topic {idx}").strip()
            t_type = str(
                topic.get("TypeIdentifier")
                or topic.get("type_identifier")
                or topic.get("type")
                or ""
            ).strip()
            t_url = str(topic.get("Url") or topic.get("url") or "").strip()
            t_filename = str(
                topic.get("filename")
                or topic.get("Filename")
                or topic.get("html_file")
                or ""
            ).strip()
            t_mod = str(topic.get("LastModifiedDate") or topic.get("last_modified") or "").strip()
            t_due = str(
                topic.get("DueDate")
                or topic.get("due_date")
                or topic.get("EndDate")
                or topic.get("end_date")
                or ""
            ).strip()
            t_module_override = str(
                topic.get("module_path") or topic.get("module") or ""
            ).strip()
            records.append(
                {
                    "topic_id": tid,
                    "module_path": t_module_override or mod_path,
                    "title": t_title,
                    "type_identifier": t_type,
                    "activity_type": topic.get("ActivityType"),
                    "url": t_url,
                    "filename": t_filename,
                    "last_modified": t_mod,
                    "due_date": t_due,
                }
            )

        submodules = mod.get("Modules") or mod.get("modules") or []
        for s_idx, sub in enumerate(submodules, start=1):
            if isinstance(sub, dict):
                walk_module(sub, mod_path, f"{mod_seq}-{s_idx}")

    if isinstance(toc_data, list):
        for m_idx, entry in enumerate(toc_data, start=1):
            if isinstance(entry, dict):
                if "Topics" in entry or "topics" in entry or "Modules" in entry or "modules" in entry:
                    walk_module(entry, "", str(m_idx))
                else:
                    walk_module({"Title": entry.get("module_path") or "Course Content", "Topics": [entry]}, "", str(m_idx))
        return records

    if isinstance(toc_data, dict):
        modules = toc_data.get("Modules") or toc_data.get("modules") or []
        for m_idx, mod in enumerate(modules, start=1):
            if isinstance(mod, dict):
                walk_module(mod, "", str(m_idx))
        flat_topics = toc_data.get("Topics") or toc_data.get("topics") or []
        if flat_topics:
            walk_module({"Title": "Course Content", "Topics": flat_topics}, "", "flat")
    return records


def _index_dir_files(root: Path | None) -> list[Path]:
    """Return sorted list of files under a directory if it exists."""
    if root is None or not root.exists():
        return []
    return sorted(p for p in root.rglob("*") if p.is_file())


def _norm_filename_key(name: str) -> str:
    """Normalize punctuation, spaces, and underscores for browser download matching."""
    return re.sub(r"[^a-z0-9.]+", "_", name.strip().lower()).strip("_")


def _match_topic_file(
    topic: dict[str, Any],
    candidates: list[Path],
    used_files: set[Path],
) -> Path | None:
    """Match a topic to a local file in downloads-dir or html-dir."""
    if not candidates:
        return None
    available = [p for p in candidates if p not in used_files]
    if not available:
        return None

    topic_id = topic["topic_id"]
    url_base = ""
    if topic["url"]:
        parsed_path = urlparse(topic["url"]).path
        url_base = unquote(Path(parsed_path).name)
    explicit_name = topic.get("filename", "")
    title_slug = slugify(topic["title"], fallback="")

    # 1. Exact, normalized space/underscore, or .zip-wrapped filename match
    for target_name in (explicit_name, url_base):
        if not target_name:
            continue
        target_low = target_name.lower()
        target_norm = _norm_filename_key(target_name)
        target_stem_norm = _norm_filename_key(Path(target_name).stem)
        for p in available:
            p_low = p.name.lower()
            p_norm = _norm_filename_key(p.name)
            if p_low == target_low or p_norm == target_norm:
                return p
            if p_norm == f"{target_norm}.zip" or _norm_filename_key(p.stem) == target_stem_norm:
                return p

    # 2. Match by topic_id stem or prefix
    tid_low = topic_id.lower()
    for p in available:
        stem_low = p.stem.lower()
        if stem_low == tid_low or stem_low.startswith(f"{tid_low}_") or stem_low.startswith(f"{tid_low}-"):
            return p

    # 3. Match by sanitized title slug
    if title_slug:
        for p in available:
            if slugify(p.stem, fallback="") == title_slug:
                return p
    return None


def _default_config(
    course_code: str,
    title: str,
    url: str,
    org_unit_id: str,
    profile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    prof = profile or {}
    lock_mode = str(prof.get("default_lock_mode") or "local_only")
    if lock_mode not in LOCK_MODES:
        lock_mode = "local_only"
    lock_to_level = {
        "local_only": "level_1_open",
        "local_and_notebooklm": "level_2_research",
        "strict_notebooklm": "level_3_locked",
    }
    base_cfg: dict[str, Any] = {
        "schema_version": "1.0",
        "course_code": course_code,
        "course_title": title or course_code,
        "brightspace_url": url,
        "org_unit_id": org_unit_id,
        "source_lock_mode": lock_mode,
        "strictness_level": lock_to_level[lock_mode],
        "custom_instructions_length_mode": "Default",
        "custom_instructions_hash": "",
        "custom_instructions_synced_at": None,
        "workflow_mode": "antigravity_default",
        "storage_mode": "google_drive",
        "include_videos": bool(prof.get("include_videos", False)),
        "sync": {
            "google_drive": {
                "enabled": bool(prof.get("default_google_drive_enabled", False)),
                "root_folder_id": prof.get("drive_folder_id") or None,
                "root_folder_name": str(prof.get("drive_folder_name") or ""),
                "folder_id": None,
                "folder_name": course_code,
                "last_indexed_at": None,
            },
            "notebooklm": {
                "enabled": bool(prof.get("default_notebooklm_enabled", False)),
                "notebook_id": None,
                "notebook_url": "",
                "max_sources": RECOMMENDED_MAX_NLM_SOURCES,
                "last_usage": None,
                "sources_dirty_chat_reset_needed": False,
            },
            "gemini_web": {
                "thread_url": "",
                "session_mode": "continue",
                "status": "idle",
                "status_message": "",
                "last_refined_at": None,
                "last_entry_id": None,
                "last_prompt": "",
                "default_triggers": [
                    "/plan",
                    "/ponytail-review",
                    "/grill-me",
                    "@match-my-writing-style",
                ],
            },
            "notion": {
                "enabled": bool(prof.get("default_notion_enabled", False)),
                "course_page_id": None,
                "course_page_url": "",
                "last_synced_at": None,
            },
        },
    }
    return migrate_strictness_config(base_cfg)


def _default_manifest(course_code: str) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "course_code": course_code,
        "updated_at": utc_now_iso(),
        "screen_summary": {},
        "items": {},
    }


def _render_course_agents_md(course_code: str, title: str) -> str:
    return (
        f"# {course_code} Study Workspace Instructions\n\n"
        f"Course: {title or course_code}\n\n"
        "## Hard Invariants\n"
        "- Graded quizzes, exams, surveys, and graded LTI assessment URLs are excluded and never scraped.\n"
        "- Only primary course files in `sources/` and `pages/` belong in NotebookLM Sources.\n"
        "- Keep `notes/`, `style-guides/`, `sources/03-Discovery-Reports/`, `manifest.json`, `course_config.json`, `sync_report.md`, `AGENTS.md`, `CLAUDE.md`, and `notebooklm_custom_instructions.txt` out of active NotebookLM Sources.\n"
        "- Respect active `strictness_level` (`level_1_open`, `level_2_research`, `level_3_locked`) and print the verbatim Hard-Stop Brick Banner if full-text primary/secondary sources are missing.\n\n"
        "## 3-Course Engineering Baseline (GNG5301, ITD7100, Research Skills)\n"
        "- Communication (GNG5301): Tailor depth to the audience without distorting facts; state Problem before Solution; declare Out-of-Scope bounds; avoid overclaiming; separate verified results, untested paths, and open risks; address Can we / Should we / How should we.\n"
        "- Ethics & Integrity (ITD7100): Apply the 6 ICAI values, 8 ethical AI principles, Intellectual Ownership Test (defend arguments aloud without AI), upfront instructor approval, AI-use disclosure (tools, stages, limits), and confidential IP custody.\n"
        "- Research Discipline: Follow the Wikipedia Rule (discovery only, never primary evidence), Scopus Boolean multi-sort expanded-abstract PDF screening, 3-pass reading with predatory-journal checks, Retrieve Full-Text PDF cascade across all strictness levels, and Zotero/DOI hygiene.\n\n"
        "## 3-Pool Quota Router (Antigravity as Hub)\n"
        "| Task / Stage | Recommended Pool | Why |\n"
        "| :--- | :--- | :--- |\n"
        "| Brightspace sync, Drive sync, `.docx` diffs, local scripts, LaTeX/Excel | **Antigravity Local** | Local file access and verification tools |\n"
        "| Grounded course Q&A, citations, flashcards, quizzes, mind maps, Studio outputs | **NotebookLM API Pool** | Separate quota and source-grounded RAG |\n"
        "| Selective topic discovery and prompt refinement | **Gemini Web / Deep Research** | Preserves Antigravity and NotebookLM study pools |\n"
    )


def _render_course_claude_md(course_code: str, title: str) -> str:
    return (
        f"# {course_code} Claude Code Workspace Instructions\n\n"
        f"Course: {title or course_code}\n\n"
        "## Grounding & Environment Boundaries\n"
        "- Claude Code operates in `local_only` mode on workspace files (no built-in NotebookLM or Gemini web quota pools here).\n"
        "- Read `COURSE_INDEX.md` and `notes/summaries/` first, then verify details directly in `sources/` and `pages/`.\n"
        "- Graded quizzes, exams, surveys, and graded LTI assessment URLs are excluded and never scraped.\n"
        "- Keep `sources/` and `pages/` clean; quarantine discovery outputs in `sources/03-Discovery-Reports/`; save deliverables under `notes/` and Style Cards in `style-guides/`.\n"
        "- Use plugin skills `/course-init`, `/course-ingest`, `/course-qa`, `/course-sources`, `/study-sets`, `/setup`, and subagents in `.claude/agents/`.\n"
        "- Deliverable rules under `notes/**`, `drafts/**`, and `**/*.docx` live in `.claude/rules/deliverables.md`.\n"
    )


def _render_deliverables_rule_md(course_code: str, title: str) -> str:
    return (
        "---\n"
        'paths:\n'
        '  - "notes/**"\n'
        '  - "drafts/**"\n'
        '  - "**/*.docx"\n'
        "---\n\n"
        f"# {course_code} Deliverable Standards ({title or course_code})\n\n"
        "- Ground every technical claim, figure, and citation in verified full-text PDFs or local course files (`sources/`, `pages/`).\n"
        "- Never invent citations, statutory section numbers, page numbers, or unuploaded titles from memory.\n"
        "- Under `level_2_research` or `level_3_locked`, enforce rubric full-text source quotas and stop with the verbatim Hard-Stop Brick Banner when required files are missing.\n"
        "- Apply GNG5301 framing (Problem before Solution, Out-of-Scope, verified vs. untested vs. open risks), ITD7100 Intellectual Ownership Test + AI disclosure, and IEEE/Zotero metadata checks.\n"
        "- Use `diff_docx.py` for format-only edits on shared `.docx` files so teammate wording remains untouched.\n"
    )


def _render_gitignore() -> str:
    return (
        "sources/\n"
        "pages/\n"
        ".sync_staging/\n"
        ".brightspace-sync/\n"
        "*.pdf\n"
        "*.pptx\n"
        "*.docx\n"
        "*.zip\n"
        ".env\n"
        "*cookies*\n"
        "*token*\n"
        ".DS_Store\n"
        "Thumbs.db\n"
    )


def _resolve_courses_root_cli(
    explicit_root: str = "",
    profile: dict[str, Any] | None = None,
) -> Path:
    """Resolve courses root: explicit arg > BRIGHTSPACE_COURSES_ROOT > profile.json > default."""
    for candidate in (explicit_root, os.environ.get("BRIGHTSPACE_COURSES_ROOT", "")):
        trimmed = str(candidate or "").strip()
        if trimmed and "${" not in trimmed:
            return Path(trimmed).expanduser()
    prof = profile if profile is not None else load_user_profile()
    prof_root = str(prof.get("courses_root") or "").strip()
    if prof_root and "${" not in prof_root:
        return Path(prof_root).expanduser()
    return Path.home() / "Downloads"


_IGNORED_SCAN_DIRS = {"node_modules", "__pycache__", ".git", ".sync_staging"}


def _discover_course_dirs_2level(root: Path) -> list[Path]:
    """Discover course workspaces up to 2 levels deep under root, skipping hidden/ignored dirs."""
    found: list[Path] = []
    if not root.is_dir():
        return found
    for child in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if not child.is_dir() or child.name.startswith(".") or child.name in _IGNORED_SCAN_DIRS:
            continue
        if (child / "course_config.json").is_file() and (child / "manifest.json").is_file():
            found.append(child)
            continue
        for grandchild in sorted(child.iterdir(), key=lambda p: p.name.lower()):
            if (
                not grandchild.is_dir()
                or grandchild.name.startswith(".")
                or grandchild.name in _IGNORED_SCAN_DIRS
            ):
                continue
            if (grandchild / "course_config.json").is_file() and (grandchild / "manifest.json").is_file():
                found.append(grandchild)
    return found


def cmd_init(args: argparse.Namespace) -> int:
    """Scaffold an isolated per-course study workspace."""
    profile = load_user_profile()
    course_code = sanitize_windows_segment(args.course.strip(), fallback="COURSE")
    root = _resolve_courses_root_cli(args.root or "", profile)
    course_dir = root / course_code
    course_dir.mkdir(parents=True, exist_ok=True)

    for cat_dir, _ in CATEGORY_DIRS:
        (course_dir / "sources" / cat_dir).mkdir(parents=True, exist_ok=True)
    for extra in WORKSPACE_EXTRA_DIRS:
        (course_dir / extra).mkdir(parents=True, exist_ok=True)

    config_path = course_dir / "course_config.json"
    if not config_path.exists():
        cfg = _default_config(course_code, args.title or "", args.url or "", args.org_unit_id or "", profile)
        wf_mode = str(getattr(args, "workflow_mode", "") or "").strip()
        st_mode = str(getattr(args, "storage_mode", "") or "").strip()
        if wf_mode:
            cfg["workflow_mode"] = wf_mode
        if st_mode:
            cfg["storage_mode"] = st_mode
        save_json_atomic(config_path, cfg)

    manifest_path = course_dir / "manifest.json"
    if not manifest_path.exists():
        save_json_atomic(manifest_path, _default_manifest(course_code))

    agents_path = course_dir / "AGENTS.md"
    if not agents_path.exists():
        agents_path.write_text(_render_course_agents_md(course_code, args.title or ""), encoding="utf-8")

    claude_path = course_dir / "CLAUDE.md"
    if not claude_path.exists():
        claude_path.write_text(_render_course_claude_md(course_code, args.title or ""), encoding="utf-8")

    plugin_root = Path(__file__).resolve().parent.parent
    plugin_root_posix = plugin_root.as_posix()
    claude_ext_dir = plugin_root / "extensions" / "claude-code" / ".claude"
    agents_src = claude_ext_dir / "agents"
    if agents_src.is_dir():
        dst_dir = course_dir / ".claude" / "agents"
        dst_dir.mkdir(parents=True, exist_ok=True)
        for tmpl in agents_src.glob("*.md"):
            dst_file = dst_dir / tmpl.name
            if not dst_file.exists():
                rendered = tmpl.read_text(encoding="utf-8").replace(
                    "${CLAUDE_PLUGIN_ROOT}", plugin_root_posix
                )
                dst_file.write_text(rendered, encoding="utf-8")

    rules_dir = course_dir / ".claude" / "rules"
    rules_dir.mkdir(parents=True, exist_ok=True)
    deliv_rule = rules_dir / "deliverables.md"
    if not deliv_rule.exists():
        deliv_rule.write_text(
            _render_deliverables_rule_md(course_code, args.title or ""), encoding="utf-8"
        )

    gitignore_path = course_dir / ".gitignore"
    if not gitignore_path.exists():
        gitignore_path.write_text(_render_gitignore(), encoding="utf-8")

    print(f"Initialized course workspace: {course_dir}")
    return 0


def _build_sync_report(course_code: str, manifest: dict[str, Any]) -> str:
    """Generate markdown audit ledger from manifest items and 3-gate screening summary."""
    items = list(manifest.get("items", {}).values())
    counts: dict[str, int] = {
        "downloaded": 0,
        "extracted_html": 0,
        "external_link_logged": 0,
        "excluded_assessment": 0,
        "needs_manual_action": 0,
    }
    for item in items:
        st = item.get("status", "")
        counts[st] = counts.get(st, 0) + 1

    lines = [
        f"# {course_code} Sync Report",
        "",
        f"Updated: {manifest.get('updated_at', '')}",
        f"Total Topics: {len(items)}",
        "",
        "## Status Counts",
        "",
    ]
    for st, cnt in counts.items():
        lines.append(f"- `{st}`: {cnt}")

    screen = manifest.get("screen_summary") or {}
    if screen:
        lines.extend(
            [
                "",
                "## 3-Gate Screening Summary",
                "",
                f"- Screen 1 (Quizzes/Exams Excluded): {screen.get('screen1_excluded_assessments', 0)}",
                f"- Screen 1 (Large/Raw Videos Bookmarked): {screen.get('screen1_videos_bookmarked', 0)}",
                f"- Screen 2 (Download Integrity Failures): {screen.get('screen2_integrity_failures', 0)}",
                f"- Screen 3 (Unsorted Items): {screen.get('screen3_unsorted_count', 0)}",
                f"- Screen 3 (NotebookLM Eligible Active): {screen.get('screen3_nlm_eligible_count', 0)}",
                f"- All Screens Passed: {screen.get('passed_all_screens', False)}",
            ]
        )

    lines.extend(
        [
            "",
            "## Topic Mapping Table",
            "",
            "| Topic ID | Status | Category | Original Filename | Local Path |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    for item in sorted(items, key=lambda x: str(x.get("topic_id", ""))):
        tid = str(item.get("topic_id", "")).replace("|", "\\|")
        st = str(item.get("status", ""))
        cat = str(item.get("category", ""))
        orig = str(item.get("original_filename", "") or "-").replace("|", "\\|")
        lpath = str(item.get("local_path", "") or "-").replace("|", "\\|")
        lines.append(f"| {tid} | {st} | {cat} | {orig} | {lpath} |")

    manual_items = [i for i in items if i.get("status") == "needs_manual_action"]
    lines.extend(["", "## Manual Action Checklist", ""])
    if not manual_items:
        lines.append("- None. All eligible topics were processed.")
    else:
        for item in manual_items:
            title = item.get("title", item.get("topic_id", ""))
            reason = item.get("notes", "Manual download required")
            url = item.get("source_url", "")
            suffix = f" ({url})" if url else ""
            lines.append(f"- [ ] **{title}** [{item.get('topic_id')}]: {reason}{suffix}")
    lines.append("")
    return "\n".join(lines)


def _yaml_quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def build_custom_instructions(
    course_dir: Path,
    max_chars: int = MAX_CUSTOM_INSTRUCTIONS_CHARS,
    mode: str = "private_course",
    length_mode: str | None = None,
) -> str:
    """Build NotebookLM Configure Chat > Custom instructions strictly capped at max_chars."""
    bundle = build_custom_instructions_bundle(
        course_dir,
        max_chars=max_chars,
        mode=mode,
        length_mode=length_mode,
    )
    return bundle["instructions"]


def is_item_nlm_supported(item: dict[str, Any]) -> tuple[bool, str]:
    """Validate whether an item is an eligible primary source for NotebookLM."""
    if item.get("status") == "excluded_assessment":
        return False, "Refusing to enable excluded_assessment item."
    if item.get("is_primary_source") is not True:
        return False, "Refusing to enable item with is_primary_source=False."
    if is_discovery_quarantined(item):
        return False, "Refusing to enable discovery-quarantined item."
    lp = item.get("local_path")
    if lp:
        if not is_primary_local_path(lp):
            return False, "Refusing to enable item with local_path outside sources/ or pages/."
        ext = Path(str(lp)).suffix.lower()
        if ext not in NOTEBOOKLM_ALLOWED_EXTENSIONS:
            return False, f"Extension {ext or '(none)'} is not supported by NotebookLM."
        return True, ""
    if item.get("drive_file_id"):
        forbidden_low = {p.lower() for p in NOTEBOOKLM_FORBIDDEN_PATHS}
        name_hint = str(item.get("original_filename") or item.get("title") or "").strip()
        for candidate in (name_hint, str(item.get("title") or "").strip()):
            base_low = Path(candidate.replace("\\", "/")).name.lower()
            if base_low and base_low in forbidden_low:
                return False, f"Refusing to enable forbidden internal file '{candidate}'."
        ext = Path(name_hint).suffix.lower() if name_hint else ""
        if ext and ext not in NOTEBOOKLM_ALLOWED_EXTENSIONS:
            return False, f"Extension {ext} is not supported by NotebookLM."
        return True, ""
    return False, "Refusing to enable item without local_path or drive_file_id."


def _is_notebooklm_eligible(item: dict[str, Any]) -> bool:
    if item.get("active_for_query") is not True:
        return False
    ok, _ = is_item_nlm_supported(item)
    return ok


def _item_needs_nlm_add(item: dict[str, Any]) -> bool:
    if not _is_notebooklm_eligible(item):
        return False
    sha = item.get("sha256")
    if sha:
        return item.get("notebooklm_synced_sha256") != sha
    return bool(item.get("drive_file_id")) and not item.get("notebooklm_source_id")


def _item_needs_nlm_remove(item: dict[str, Any]) -> bool:
    return bool(
        (item.get("notebooklm_synced_sha256") or item.get("notebooklm_source_id"))
        and not _is_notebooklm_eligible(item)
    )


def compute_lock_status(course_dir: Path) -> dict[str, Any]:
    """Compute NotebookLM source-lock verification status and policy violations."""
    cdir = Path(course_dir)
    config, manifest = load_course_state(cdir)
    migrated_cfg = migrate_strictness_config(config)
    items = list(manifest.get("items", {}).values())

    lock_mode = str(migrated_cfg.get("source_lock_mode", "local_only"))
    nlm_cfg = config.get("sync", {}).get("notebooklm", {})
    notebooklm_enabled = bool(nlm_cfg.get("enabled", False))
    notebook_url = str(nlm_cfg.get("notebook_url") or "").strip()
    dirty_reset = bool(nlm_cfg.get("sources_dirty_chat_reset_needed", False))

    active_items = [i for i in items if i.get("active_for_query") is True]
    primary_items = [i for i in items if i.get("is_primary_source") is True]
    active_count = len(active_items)
    total_primary_count = len(primary_items)

    pending_nlm_add_count = sum(1 for i in items if _item_needs_nlm_add(i))
    pending_nlm_remove_count = sum(1 for i in items if _item_needs_nlm_remove(i))
    pending_nlm_sync_count = pending_nlm_add_count + pending_nlm_remove_count

    violations: list[str] = []
    if lock_mode != "strict_notebooklm":
        violations.append(f"source_lock_mode is '{lock_mode}' (requires 'strict_notebooklm').")
    if not notebooklm_enabled:
        violations.append("sync.notebooklm.enabled is false.")
    if not notebook_url:
        violations.append("sync.notebooklm.notebook_url is empty.")
    if active_count == 0:
        violations.append("No active primary sources are selected.")

    for item in active_items:
        tid = item.get("topic_id", "unknown")
        ok, reason = is_item_nlm_supported(item)
        if not ok:
            violations.append(f"Active item '{tid}': {reason}")

    is_securely_locked = len(violations) == 0

    if is_securely_locked:
        quota_pool_label = "NotebookLM API Pool"
        if pending_nlm_sync_count > 0:
            status_label = f"LOCKED \u00b7 Sync Pending ({pending_nlm_sync_count})"
        else:
            status_label = "LOCKED \u00b7 NotebookLM Primary Sources"
    else:
        quota_pool_label = "Hybrid Pool" if lock_mode == "local_and_notebooklm" else "Antigravity Local"
        status_label = "UNLOCKED \u00b7 Local / Mixed"

    max_sources = int(nlm_cfg.get("max_sources") or RECOMMENDED_MAX_NLM_SOURCES)
    quota_status = evaluate_rubric_quotas(migrated_cfg, manifest)

    return {
        "is_securely_locked": is_securely_locked,
        "lock_mode": lock_mode,
        "strictness_level": migrated_cfg["strictness_level"],
        "rubric_quotas": migrated_cfg["rubric_quotas"],
        "provenance_loss_confirmed": migrated_cfg["provenance_loss_confirmed"],
        "quota_status": quota_status,
        "notebooklm_enabled": notebooklm_enabled,
        "notebook_url": notebook_url,
        "sources_dirty_chat_reset_needed": dirty_reset,
        "active_count": active_count,
        "total_primary_count": total_primary_count,
        "pending_nlm_sync_count": pending_nlm_sync_count,
        "pending_nlm_remove_count": pending_nlm_remove_count,
        "over_nlm_cap": active_count > max_sources,
        "max_sources": max_sources,
        "last_usage": nlm_cfg.get("last_usage"),
        "screen_summary": manifest.get("screen_summary") or {},
        "quota_pool_label": quota_pool_label,
        "status_label": status_label,
        "violations": violations,
    }


def _collect_pending_drive_items(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    """Return primary manifest items needing upload or update on Google Drive."""
    pending: list[dict[str, Any]] = []
    for item in manifest.get("items", {}).values():
        lp = str(item.get("local_path") or "")
        sha = str(item.get("sha256") or "")
        if not is_primary_local_path(lp) or not sha:
            continue
        if item.get("drive_synced_sha256") != sha or not item.get("drive_file_id"):
            enriched = dict(item)
            p_lp = Path(lp)
            enriched["drive_bucket"] = "single_folder"
            enriched["drive_subpath"] = ""
            enriched["drive_upload_name"] = (
                f"P_{p_lp.parent.name}_{p_lp.name}" if lp.startswith("pages/") else p_lp.name
            )
            pending.append(enriched)
    return pending


def cmd_sync_plan(args: argparse.Namespace) -> int:
    """Output pending items for google_drive or notebooklm sync."""
    course_dir = Path(args.course_dir)
    config, manifest = load_course_state(course_dir)
    target = args.target

    sync_cfg = config.get("sync", {}).get(target, {})
    if not sync_cfg.get("enabled", False):
        print(
            f"Sync target '{target}' is disabled for {config.get('course_code', course_dir.name)}. "
            f"Set sync.{target}.enabled = true in course_config.json after user confirmation."
        )
        return 2

    items = list(manifest.get("items", {}).values())
    pending: list[dict[str, Any]] = []

    to_remove: list[dict[str, Any]] = []

    inst_bundle: dict[str, Any] | None = None
    if target == "google_drive":
        pending = _collect_pending_drive_items(manifest)
    elif target == "notebooklm":
        for item in items:
            if _item_needs_nlm_add(item):
                enriched = dict(item)
                did = item.get("drive_file_id") or ""
                enriched["drive_url"] = f"https://drive.google.com/file/d/{did}/view" if did else ""
                pending.append(enriched)
            elif _item_needs_nlm_remove(item):
                to_remove.append(item)
        inst_bundle = write_custom_instructions_file(
            course_dir,
            max_chars=MAX_CUSTOM_INSTRUCTIONS_CHARS,
            mode="private_course",
        )

    payload: dict[str, Any] = {
        "target": target,
        "course_code": config.get("course_code", course_dir.name),
        "count": len(pending),
        "items": pending,
    }
    if target == "google_drive":
        payload["single_folder"] = True
        payload["folder_id"] = sync_cfg.get("folder_id")
    elif target == "notebooklm":
        total_eligible = sum(1 for i in items if _is_notebooklm_eligible(i))
        max_sources = int(sync_cfg.get("max_sources") or RECOMMENDED_MAX_NLM_SOURCES)
        payload["remove_count"] = len(to_remove)
        payload["to_remove"] = to_remove
        payload["total_eligible_active"] = total_eligible
        payload["recommended_max_sources"] = max_sources
        payload["over_source_cap"] = total_eligible > max_sources
        if inst_bundle is not None:
            payload["custom_instructions_meta"] = {
                "path": inst_bundle["path"],
                "char_count": inst_bundle["char_count"],
                "max_chars": inst_bundle["max_chars"],
                "hash": inst_bundle["hash"],
                "length_mode": inst_bundle["length_mode"],
                "drift_detected": inst_bundle["drift_detected"],
                "push_params_required": {
                    "goal": "custom",
                    "response_length": inst_bundle["length_mode"].lower(),
                },
            }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


def _notion_item_fingerprint(item: dict[str, Any]) -> str:
    """Return a stable fingerprint for a manifest item even when sha256 is empty."""
    sha = str(item.get("sha256") or "").strip()
    if sha:
        return sha
    sig = "|".join(
        [
            str(item.get("title") or ""),
            str(item.get("due_date") or ""),
            str(item.get("module_path") or ""),
            str(item.get("status") or ""),
        ]
    )
    return compute_sha256_bytes(sig.encode("utf-8"))[:16]


def _infer_assessment_type(title: str, item: dict[str, Any]) -> str:
    """Classify an assessment or deadline row for Notion select tags."""
    low = title.lower()
    t_type = str(item.get("type_identifier") or "").lower()
    if "final" in low:
        return "Final Assessment"
    if "exam" in low or "midterm" in low or t_type == "exam":
        return "Exam"
    if "quiz" in low or t_type == "quiz" or item.get("status") == "excluded_assessment":
        return "Quiz"
    return "Assignment"


def _parse_deadlines_md(course_dir: Path) -> list[dict[str, str]]:
    """Parse fallback dated rows from DEADLINES.md when manifest items lack due_date."""
    dead_path = course_dir / "DEADLINES.md"
    if not dead_path.is_file():
        return []
    rows: list[dict[str, str]] = []
    for raw in dead_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line.startswith("|") or line.startswith("| Due Date") or line.startswith("| ---"):
            continue
        parts = [p.strip() for p in line.strip("|").split("|")]
        if len(parts) >= 3 and parts[0]:
            rows.append({"due_date": parts[0], "title": parts[1], "module_path": parts[2]})
    return rows


def cmd_notion_plan(args: argparse.Namespace) -> int:
    """Build deterministic single-course or semester-wide JSON payload for Notion Hub sync."""
    profile = load_user_profile()
    include_synced = bool(getattr(args, "include_synced", False))

    course_dirs: list[Path] = []
    if getattr(args, "course_dir", ""):
        course_dirs = [Path(args.course_dir)]
    else:
        raw_root = str(getattr(args, "courses_root", "") or profile.get("courses_root") or "")
        root = Path(raw_root).expanduser() if raw_root else (Path.home() / "Downloads")
        if root.is_dir():
            for child in sorted(root.iterdir(), key=lambda p: p.name.lower()):
                if child.is_dir() and (child / "course_config.json").is_file() and (child / "manifest.json").is_file():
                    course_dirs.append(child)

    courses: list[dict[str, Any]] = []
    modules: list[dict[str, Any]] = []
    assessments: list[dict[str, Any]] = []

    for cdir in course_dirs:
        config, manifest = load_course_state(cdir)
        code = str(config.get("course_code") or cdir.name)
        items = manifest.get("items", {})
        sync = config.get("sync", {})
        drive_cfg = sync.get("google_drive", {})
        nlm_cfg = sync.get("notebooklm", {})
        notion_cfg = sync.get("notion", {})

        folder_id = str(drive_cfg.get("folder_id") or "").strip()
        drive_url = f"https://drive.google.com/drive/folders/{folder_id}" if folder_id else ""
        active_count = sum(1 for it in items.values() if _is_notebooklm_eligible(it))

        mod_groups: dict[str, list[dict[str, Any]]] = {}
        course_assess: list[dict[str, Any]] = []
        seen_titles: set[str] = set()

        for tid, item in items.items():
            mod_path = str(item.get("module_path") or "General")
            status = str(item.get("status") or "")
            if status != "excluded_assessment":
                mod_groups.setdefault(mod_path, []).append(item)

            is_assess = status == "excluded_assessment"
            cat = str(item.get("category") or "")
            due = str(item.get("due_date") or "").strip() or None
            if is_assess or cat == "03-Assignments-Projects" or due:
                title = str(item.get("title") or tid)
                seen_titles.add(title.lower())
                fp = _notion_item_fingerprint(item)
                needs_sync = (item.get("notion_synced_sha256") != fp) or not item.get("notion_page_id")
                if include_synced or needs_sync:
                    course_assess.append(
                        {
                            "course_code": code,
                            "topic_id": tid,
                            "title": title,
                            "due_date": due,
                            "module_path": mod_path,
                            "assessment_type": _infer_assessment_type(title, item),
                            "is_excluded_assessment": is_assess,
                            "notion_page_id": item.get("notion_page_id"),
                            "fingerprint": fp,
                            "needs_sync": needs_sync,
                        }
                    )

        for idx, dl in enumerate(_parse_deadlines_md(cdir), start=1):
            clean_title = dl["title"].replace(" [Assessment]", "").strip()
            if clean_title.lower() in seen_titles:
                continue
            course_assess.append(
                {
                    "course_code": code,
                    "topic_id": f"deadline-{idx}",
                    "title": clean_title,
                    "due_date": dl["due_date"],
                    "module_path": dl["module_path"],
                    "assessment_type": _infer_assessment_type(clean_title, {}),
                    "is_excluded_assessment": "[Assessment]" in dl["title"],
                    "notion_page_id": None,
                    "fingerprint": "",
                    "needs_sync": True,
                }
            )

        for mod_path, mod_items in mod_groups.items():
            mod_title = mod_path.split(" / ")[-1]
            summary_rel = f"notes/summaries/{slugify(mod_title, fallback='module')}.md"
            sample_paths = [
                str(it.get("local_path"))
                for it in mod_items
                if it.get("local_path") and is_primary_local_path(str(it.get("local_path")))
            ][:5]
            modules.append(
                {
                    "course_code": code,
                    "module_key": f"{code}::{slugify(mod_path, fallback='general')}",
                    "module_path": mod_path,
                    "summary_path": summary_rel if (cdir / summary_rel).is_file() else "",
                    "file_count": len(mod_items),
                    "sample_paths": sample_paths,
                }
            )

        assessments.extend(course_assess)
        courses.append(
            {
                "course_code": code,
                "course_title": str(config.get("course_title") or code),
                "course_dir": cdir.as_posix(),
                "brightspace_url": str(config.get("brightspace_url") or ""),
                "google_drive_url": drive_url,
                "notebooklm_url": str(nlm_cfg.get("notebook_url") or ""),
                "notion_enabled": bool(notion_cfg.get("enabled", False)),
                "course_page_id": notion_cfg.get("course_page_id"),
                "course_page_url": str(notion_cfg.get("course_page_url") or ""),
                "last_synced_at": notion_cfg.get("last_synced_at"),
                "topic_count": len(items),
                "has_items": len(items) > 0,
                "active_source_count": active_count,
                "module_count": len(mod_groups),
                "assessment_count": len(course_assess),
            }
        )

    payload = {
        "schema_version": "1.0",
        "profile_notion": {
            "enabled": bool(profile.get("default_notion_enabled", False)),
            "notion_hub_page_id": str(profile.get("notion_hub_page_id") or ""),
            "notion_hub_url": str(profile.get("notion_hub_url") or ""),
            "notion_courses_ds_id": str(profile.get("notion_courses_ds_id") or ""),
            "notion_modules_ds_id": str(profile.get("notion_modules_ds_id") or ""),
            "notion_deadlines_ds_id": str(profile.get("notion_deadlines_ds_id") or ""),
            "notion_theme": str(profile.get("notion_theme") or "swamp_frog"),
            "notion_term": str(profile.get("notion_term") or ""),
        },
        "course_count": len(courses),
        "courses": courses,
        "modules": modules,
        "assessments": assessments,
        "pending_assessment_count": sum(1 for a in assessments if a.get("needs_sync")),
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


def _apply_mark_synced_item(
    item: dict[str, Any], target: str, remote_id: str, removed: bool
) -> None:
    """Apply a single remote sync or removal update to a manifest item."""
    sha = item.get("sha256") or ""
    if target == "google_drive":
        if removed:
            item["drive_synced_sha256"] = None
            item["drive_file_id"] = None
        else:
            item["drive_synced_sha256"] = sha
            if remote_id:
                item["drive_file_id"] = remote_id
    elif target == "notebooklm":
        if removed:
            item["notebooklm_synced_sha256"] = None
            item["notebooklm_source_id"] = None
        else:
            item["notebooklm_synced_sha256"] = sha
            if remote_id:
                item["notebooklm_source_id"] = remote_id
    elif target == "notion":
        if removed:
            item["notion_synced_sha256"] = None
            item["notion_page_id"] = None
        else:
            item["notion_synced_sha256"] = _notion_item_fingerprint(item)
            if remote_id:
                item["notion_page_id"] = remote_id


def cmd_mark_synced(args: argparse.Namespace) -> int:
    """Record remote sync completion or removal for one or more topics in manifest.json."""
    course_dir = Path(args.course_dir)
    config, manifest = load_course_state(course_dir)
    tid = str(args.topic_id or "").strip()
    batch_json = str(getattr(args, "batch_json", "") or "").strip()
    clear_chat = bool(getattr(args, "clear_chat_reset", False))
    removed = bool(getattr(args, "removed", False))
    course_page_id = str(getattr(args, "course_page_id", "") or "").strip()
    course_page_url = str(getattr(args, "course_page_url", "") or "").strip()

    if not tid and not batch_json and not clear_chat and not (args.target == "notion" and (course_page_id or course_page_url)):
        print("Provide --topic-id, --batch-json, --clear-chat-reset, or --course-page-id.", file=sys.stderr)
        return 1

    items = manifest.get("items", {})
    changed = False

    if batch_json:
        raw_batch = sys.stdin.read() if batch_json == "-" else Path(batch_json).read_text(encoding="utf-8")
        parsed_batch = json.loads(raw_batch)
        entries = parsed_batch.get("items", []) if isinstance(parsed_batch, dict) else parsed_batch
        if not isinstance(entries, list):
            print("Batch JSON must be a list or an object with an 'items' list.", file=sys.stderr)
            return 1
        updated_count = 0
        skipped_count = 0
        for entry in entries:
            if not isinstance(entry, dict):
                skipped_count += 1
                continue
            entry_tid = str(entry.get("topic_id") or "").strip()
            if not entry_tid or entry_tid not in items:
                skipped_count += 1
                continue
            entry_remote = str(entry.get("remote_id") or "").strip()
            entry_removed = bool(entry.get("removed", removed))
            _apply_mark_synced_item(items[entry_tid], args.target, entry_remote, entry_removed)
            updated_count += 1
        if updated_count > 0:
            changed = True
            manifest["updated_at"] = utc_now_iso()
            save_json_atomic(course_dir / "manifest.json", manifest)
        print(f"Batch updated {updated_count} item(s) for {args.target} ({skipped_count} skipped).")

    if tid:
        if tid not in items:
            print(f"Topic ID not found in manifest: {tid}", file=sys.stderr)
            return 1
        _apply_mark_synced_item(items[tid], args.target, str(args.remote_id or ""), removed)
        changed = True
        manifest["updated_at"] = utc_now_iso()
        save_json_atomic(course_dir / "manifest.json", manifest)
        print(f"Marked {tid} {'removed' if removed else 'synced'} for {args.target}.")

    if (
        changed
        and args.target == "notebooklm"
        and config.get("sync", {}).get("notebooklm", {}).get("enabled")
        and not clear_chat
    ):
        config.setdefault("sync", {}).setdefault("notebooklm", {})["sources_dirty_chat_reset_needed"] = True
        save_json_atomic(course_dir / "course_config.json", config)

    if clear_chat:
        config.setdefault("sync", {}).setdefault("notebooklm", {})["sources_dirty_chat_reset_needed"] = False
        save_json_atomic(course_dir / "course_config.json", config)
        print("Cleared sources_dirty_chat_reset_needed flag.")

    if args.target == "notion" and (changed or course_page_id or course_page_url):
        notion_cfg = config.setdefault("sync", {}).setdefault("notion", {})
        notion_cfg["enabled"] = True
        if course_page_id:
            notion_cfg["course_page_id"] = course_page_id
        if course_page_url:
            notion_cfg["course_page_url"] = course_page_url
        notion_cfg["last_synced_at"] = utc_now_iso()
        save_json_atomic(course_dir / "course_config.json", config)
        if course_page_id or course_page_url:
            print(f"Updated Notion course sync state for {course_dir.name}.")
    return 0


def parse_gdrive_ls_output(stdout: str) -> list[dict[str, str]]:
    """Parse gdrive readonly ls output (JSON array/object or tab/space lines) into uniform rows."""
    text = (stdout or "").strip()
    if not text:
        return []
    if text[0] in "[{":
        raw = json.loads(text)
        if raw is None:
            return []
        rows = raw.get("files", []) if isinstance(raw, dict) else raw
        if not isinstance(rows, list):
            return []
        parsed: list[dict[str, str]] = []
        for row in rows:
            if isinstance(row, dict) and row.get("id") and row.get("name"):
                parsed.append(
                    {
                        "id": str(row["id"]).strip(),
                        "name": str(row["name"]).strip(),
                        "mimeType": str(row.get("mimeType") or ""),
                    }
                )
        return parsed
    files: list[dict[str, str]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.lower().startswith(("id\t", "id ", "---")):
            continue
        parts = line.split("\t", 1) if "\t" in line else line.split(None, 1)
        if len(parts) == 2 and parts[0] and parts[1]:
            files.append({"id": parts[0].strip(), "name": parts[1].strip(), "mimeType": ""})
    return files


def _parse_gdrive_ls_entries(raw_stdout: str) -> dict[str, str]:
    """Parse gdrive readonly ls output into {name: id}."""
    return {row["name"]: row["id"] for row in parse_gdrive_ls_output(raw_stdout)}


def _extract_gdrive_upload_id(raw_stdout: str) -> str:
    """Extract Drive file ID from gdrive mutate upload --json output."""
    text = raw_stdout.strip()
    if not text:
        return ""
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return ""
    if isinstance(parsed, list) and parsed and isinstance(parsed[0], dict):
        parsed = parsed[0]
    if isinstance(parsed, dict):
        if parsed.get("id"):
            return str(parsed["id"])
        nested = parsed.get("file")
        if isinstance(nested, dict) and nested.get("id"):
            return str(nested["id"])
    return ""


def cmd_drive_upload(args: argparse.Namespace) -> int:
    """Upload pending primary files to Google Drive with --max 0 resume and 403/429 backoff."""
    course_dir = Path(args.course_dir)
    config, manifest = load_course_state(course_dir)
    sync_cfg = config.get("sync", {}).get("google_drive", {})
    if not sync_cfg.get("enabled", False):
        print(
            f"Sync target 'google_drive' is disabled for {config.get('course_code', course_dir.name)}. "
            "Set sync.google_drive.enabled = true in course_config.json after user confirmation."
        )
        return 2

    folder_id = str(getattr(args, "folder_id", "") or sync_cfg.get("folder_id") or "").strip()
    if not folder_id:
        print("Missing Google Drive folder_id (pass --folder-id or set sync.google_drive.folder_id).", file=sys.stderr)
        return 1

    pending = _collect_pending_drive_items(manifest)
    if not pending:
        print(json.dumps({
            "folder_id": folder_id,
            "uploaded": 0,
            "skipped_existing": 0,
            "failed": 0,
            "remaining": 0,
            "errors": [],
        }))
        return 0

    raw_bin = str(getattr(args, "gdrive_bin", "") or "gdrive").strip()
    gdrive_exe = shutil.which(raw_bin) or raw_bin
    try:
        ls_res = subprocess.run(
            [gdrive_exe, "readonly", "ls", folder_id, "--max", "0", "--json"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
    except FileNotFoundError:
        print(f"gdrive CLI not found: {raw_bin}", file=sys.stderr)
        return 1
    except subprocess.TimeoutExpired:
        print("gdrive readonly ls timed out after 60s.", file=sys.stderr)
        return 1
    if ls_res.returncode != 0:
        err_msg = (ls_res.stderr or ls_res.stdout or "gdrive readonly ls failed").strip()[:300]
        print(err_msg, file=sys.stderr)
        return 1

    try:
        existing_by_name = _parse_gdrive_ls_entries(ls_res.stdout)
    except json.JSONDecodeError as exc:
        print(f"Failed to parse gdrive readonly ls JSON: {exc}", file=sys.stderr)
        return 1

    if getattr(args, "dry_run", False):
        would_skip = sum(
            1
            for item in pending
            if not item.get("drive_file_id") and item["drive_upload_name"] in existing_by_name
        )
        print(json.dumps({
            "folder_id": folder_id,
            "dry_run": True,
            "pending_total": len(pending),
            "would_skip_existing": would_skip,
            "would_upload": len(pending) - would_skip,
        }))
        return 0

    raw_delays = str(getattr(args, "retry_delays", "5,15,30") or "5,15,30")
    delays = [float(x.strip()) for x in raw_delays.split(",") if x.strip()] or [5.0, 15.0, 30.0]
    max_retries = max(0, int(getattr(args, "max_retries", 3)))

    items_map = manifest.get("items", {})
    uploaded = 0
    skipped_existing = 0
    failed = 0
    changed = 0
    errors: list[str] = []
    policy_blocked = False
    rate_limit_markers = ("403", "429", "rate_limit_exceeded", "ratelimitexceeded", "userratelimitexceeded")

    try:
        for item in pending:
            if policy_blocked:
                break
            tid = item["topic_id"]
            upload_name = item["drive_upload_name"]
            sha = item["sha256"]
            src_path = course_dir / item["local_path"]
            existing_id = str(item.get("drive_file_id") or "").strip()

            if not existing_id and upload_name in existing_by_name:
                items_map[tid]["drive_file_id"] = existing_by_name[upload_name]
                items_map[tid]["drive_synced_sha256"] = sha
                skipped_existing += 1
                changed += 1
                continue

            if not src_path.is_file():
                failed += 1
                errors.append(f"{tid}: missing local file {item['local_path']}")
                continue

            for attempt in range(max_retries + 1):
                with tempfile.TemporaryDirectory() as tmp_dir:
                    if src_path.name != upload_name:
                        target_path = Path(tmp_dir) / upload_name
                        shutil.copy2(src_path, target_path)
                    else:
                        target_path = src_path

                    cmd = (
                        [gdrive_exe, "mutate", "update", existing_id, str(target_path), "--json"]
                        if existing_id
                        else [gdrive_exe, "mutate", "upload", str(target_path), "--parent", folder_id, "--json"]
                    )
                    try:
                        up_res = subprocess.run(
                            cmd,
                            capture_output=True,
                            text=True,
                            encoding="utf-8",
                            errors="replace",
                            timeout=180,
                        )
                    except subprocess.TimeoutExpired:
                        failed += 1
                        errors.append(f"{tid} ({upload_name}): gdrive upload timed out after 180s")
                        break

                if up_res.returncode == 0:
                    file_id = _extract_gdrive_upload_id(up_res.stdout) or existing_id
                    if file_id:
                        items_map[tid]["drive_file_id"] = file_id
                        existing_by_name[upload_name] = file_id
                    items_map[tid]["drive_synced_sha256"] = sha
                    uploaded += 1
                    changed += 1
                    break

                err_text = f"{up_res.stderr}\n{up_res.stdout}".strip()
                err_low = err_text.lower()
                if "violates the current security policy" in err_low:
                    failed += 1
                    errors.append(f"{tid}: {err_text[:240]}")
                    policy_blocked = True
                    break

                if attempt < max_retries and any(marker in err_low for marker in rate_limit_markers):
                    delay = delays[min(attempt, len(delays) - 1)]
                    if delay > 0:
                        time.sleep(delay)
                    continue

                failed += 1
                errors.append(f"{tid} ({upload_name}): {err_text[:180]}")
                break

            if policy_blocked:
                break
    finally:
        if changed > 0:
            manifest["updated_at"] = utc_now_iso()
            save_json_atomic(course_dir / "manifest.json", manifest)

    remaining = len(_collect_pending_drive_items(manifest))
    print(json.dumps({
        "folder_id": folder_id,
        "uploaded": uploaded,
        "skipped_existing": skipped_existing,
        "failed": failed,
        "remaining": remaining,
        "errors": errors[:10],
    }))
    return 0 if failed == 0 else 1


def cmd_report(args: argparse.Namespace) -> int:
    """Regenerate and print sync_report.md, COURSE_INDEX.md, and module summaries."""
    course_dir = Path(args.course_dir)
    config, manifest = load_course_state(course_dir)
    report_md = _build_sync_report(config.get("course_code", course_dir.name), manifest)
    (course_dir / "sync_report.md").write_text(report_md, encoding="utf-8")
    generate_course_index_and_summaries(course_dir, config, manifest)
    print(report_md)
    return 0


def cmd_profile_init(args: argparse.Namespace) -> int:
    """Save personalized defaults to ~/.brightspace-study-sync/profile.json."""
    existing = load_user_profile()
    profile = {
        "schema_version": "1.0",
        "student_name": args.name or existing.get("student_name") or "",
        "courses_root": args.root or existing.get("courses_root") or str(Path.home() / "Downloads"),
        "study_style": args.study_style or existing.get("study_style") or "balanced",
        "default_google_drive_enabled": bool(args.drive_enabled) if args.drive_enabled is not None else bool(existing.get("default_google_drive_enabled", False)),
        "drive_folder_id": args.drive_folder_id or existing.get("drive_folder_id") or "",
        "drive_folder_name": args.drive_folder_name or existing.get("drive_folder_name") or "",
        "default_notebooklm_enabled": bool(args.notebooklm_enabled) if args.notebooklm_enabled is not None else bool(existing.get("default_notebooklm_enabled", False)),
        "default_lock_mode": args.lock_mode or existing.get("default_lock_mode") or "local_only",
        "include_videos": bool(args.include_videos) if args.include_videos is not None else bool(existing.get("include_videos", False)),
        "default_notion_enabled": bool(args.notion_enabled) if getattr(args, "notion_enabled", None) is not None else bool(existing.get("default_notion_enabled", False)),
        "notion_hub_page_id": getattr(args, "notion_hub_id", "") or existing.get("notion_hub_page_id") or "",
        "notion_hub_url": getattr(args, "notion_hub_url", "") or existing.get("notion_hub_url") or "",
        "notion_courses_ds_id": getattr(args, "notion_courses_ds_id", "") or existing.get("notion_courses_ds_id") or "",
        "notion_modules_ds_id": getattr(args, "notion_modules_ds_id", "") or existing.get("notion_modules_ds_id") or "",
        "notion_deadlines_ds_id": getattr(args, "notion_deadlines_ds_id", "") or existing.get("notion_deadlines_ds_id") or "",
        "notion_theme": getattr(args, "notion_theme", "") or existing.get("notion_theme") or "swamp_frog",
        "notion_term": getattr(args, "notion_term", "") or existing.get("notion_term") or "",
        "updated_at": utc_now_iso(),
    }
    out = save_user_profile(profile)
    print(f"Saved user profile: {out}")
    print(json.dumps(profile, indent=2))
    return 0


def cmd_profile_show(_: argparse.Namespace) -> int:
    """Show the saved user profile JSON (or unconfigured status)."""
    p = get_profile_path()
    if not p.is_file():
        print(json.dumps({"configured": False, "profile_path": str(p)}))
        return 1
    data = load_user_profile()
    data["configured"] = True
    data["profile_path"] = str(p)
    print(json.dumps(data, indent=2))
    return 0


def cmd_screen_toc(args: argparse.Namespace) -> int:
    """Run Screen 1 pre-download audit on toc.json."""
    course_dir = Path(args.course_dir)
    toc_data = json.loads(Path(args.toc).read_text(encoding="utf-8"))
    result = screen_toc(course_dir, toc_data, include_videos=bool(args.include_videos))
    if args.table:
        c = result["counts"]
        print(
            f"Screen 1 TOC Audit: total={c['total_topics']} docs={c['eligible_docs']} "
            f"html={c['inline_html']} cached={c['skip_cached']} "
            f"videos_bookmarked={c['video_bookmarked']} links={c['external_links']} "
            f"excluded_assessments={c['excluded_assessment']}"
        )
    else:
        print(json.dumps(result, indent=2))
    return 0


def cmd_bundle_nlm(args: argparse.Namespace) -> int:
    """Bundle extracted Markdown pages per module so NotebookLM stays <= max_sources."""
    course_dir = Path(args.course_dir)
    config, manifest = load_course_state(course_dir)
    items = manifest.get("items", {})

    by_mod: dict[str, list[tuple[str, dict[str, Any]]]] = {}
    for tid, it in items.items():
        if (
            it.get("status") == "extracted_html"
            and it.get("is_primary_source") is True
            and str(it.get("local_path") or "").startswith("pages/")
            and not str(it.get("local_path") or "").startswith("pages/_bundled/")
        ):
            top_mod = str(it.get("module_path") or "Course Content").split(" / ")[0]
            by_mod.setdefault(top_mod, []).append((tid, it))

    bundled_dir = course_dir / "pages" / "_bundled"
    bundled_dir.mkdir(parents=True, exist_ok=True)
    created = 0

    for mod_idx, (mod_name, entries) in enumerate(by_mod.items(), start=1):
        if len(entries) <= 1:
            continue
        mod_slug = slugify(mod_name, fallback=f"module-{mod_idx}")
        out_name = f"M{mod_idx:02d}_{mod_slug}.md"
        out_path = bundled_dir / out_name
        chunks = [f"# {mod_name}", ""]
        for tid, it in entries:
            lp = course_dir / it["local_path"]
            if not lp.is_file():
                continue
            body = re.sub(r"^---[\s\S]*?---\s*", "", lp.read_text(encoding="utf-8", errors="replace")).strip()
            chunks.extend([f"## {it.get('title', tid)}", "", body, ""])
            it["active_for_query"] = False

        content_bytes = ("\n".join(chunks).rstrip() + "\n").encode("utf-8")
        out_path.write_bytes(content_bytes)
        bundle_tid = f"bundle-{mod_idx:02d}-{mod_slug[:24]}"
        items[bundle_tid] = {
            "topic_id": bundle_tid,
            "module_path": mod_name,
            "title": f"Module Bundle: {mod_name}",
            "type_identifier": "ModuleBundle",
            "status": "extracted_html",
            "category": "pages",
            "original_filename": out_name,
            "local_path": f"pages/_bundled/{out_name}",
            "source_url": "",
            "sha256": compute_sha256_bytes(content_bytes),
            "last_modified": utc_now_iso(),
            "synced_at": utc_now_iso(),
            "locked": True,
            "active_for_query": True,
            "is_primary_source": True,
            "drive_file_id": None,
            "drive_synced_sha256": None,
            "notebooklm_synced_sha256": None,
            "notebooklm_source_id": None,
            "notes": f"Consolidated {len(entries)} extracted pages for NotebookLM 50-source limit.",
        }
        created += 1

    manifest["updated_at"] = utc_now_iso()
    save_json_atomic(course_dir / "manifest.json", manifest)
    active_nlm = sum(1 for i in items.values() if _is_notebooklm_eligible(i))
    print(f"Created {created} module bundle(s). Active NotebookLM-eligible sources: {active_nlm}/{args.max_sources}")
    if created == 0 and active_nlm > args.max_sources:
        print("Remaining active sources are binary documents; toggle optional categories off in Study Sources or split into two notebooks.")
    return 0


def cmd_record_nlm_usage(args: argparse.Namespace) -> int:
    """Save a cached NotebookLM get_usage snapshot into course_config.json."""
    course_dir = Path(args.course_dir)
    snapshot = {
        "five_hour_used_pct": round(float(args.five_hour), 2),
        "weekly_used_pct": round(float(args.weekly), 2),
        "resets_at": str(args.resets_at or ""),
        "updated_at": utc_now_iso(),
    }
    targets = [course_dir]
    if getattr(args, "all_courses", False):
        targets = [
            p for p in sorted(course_dir.parent.iterdir())
            if p.is_dir() and (p / "course_config.json").is_file() and (p / "manifest.json").is_file()
        ] or [course_dir]
    updated = 0
    for target_dir in targets:
        config, _ = load_course_state(target_dir)
        config.setdefault("sync", {}).setdefault("notebooklm", {})["last_usage"] = snapshot
        save_json_atomic(target_dir / "course_config.json", config)
        updated += 1
    print(json.dumps({"updated_courses": updated, "last_usage": snapshot}, indent=2))
    return 0


def cmd_export_deadlines(args: argparse.Namespace) -> int:
    """Write DEADLINES.md and course.ics from TOC and optional calendar events JSON."""
    course_dir = Path(args.course_dir)
    config, _ = load_course_state(course_dir)
    topics = _flatten_toc(json.loads(Path(args.toc).read_text(encoding="utf-8"))) if args.toc else []
    extra = json.loads(Path(args.events).read_text(encoding="utf-8")) if args.events else []
    if isinstance(extra, dict):
        extra = extra.get("Items") or extra.get("events") or []
    count = export_deadlines(course_dir, config, topics, extra if isinstance(extra, list) else [])
    print(f"Exported {count} deadline(s) to {course_dir / 'DEADLINES.md'}")
    return 0


def _copy_clipboard_best_effort(text: str) -> bool:
    """Copy text to system clipboard using OS tools when available."""
    for cmd in (["clip"], ["pbcopy"], ["wl-copy"], ["xclip", "-selection", "clipboard"]):
        exe = shutil.which(cmd[0])
        if not exe:
            continue
        try:
            proc = subprocess.run(
                [exe, *cmd[1:]],
                input=text,
                text=True,
                encoding="utf-8",
                capture_output=True,
                timeout=5,
            )
            if proc.returncode == 0:
                return True
        except (OSError, subprocess.SubprocessError):
            continue
    return False


def cmd_status(args: argparse.Namespace) -> int:
    """Show strictness, source lock, quota, and custom instructions status."""
    cdir_arg = str(getattr(args, "course_dir", "") or "").strip()
    root_arg = str(getattr(args, "courses_root", "") or "").strip()
    targets: list[Path] = []
    if cdir_arg:
        targets = [Path(cdir_arg).expanduser()]
    else:
        root = _resolve_courses_root_cli(root_arg)
        targets = _discover_course_dirs_2level(root)
    rows: list[dict[str, Any]] = []
    for cdir in targets:
        config, manifest = load_course_state(cdir)
        lock = compute_lock_status(cdir)
        inst = build_custom_instructions_bundle(cdir)
        rows.append(
            {
                "course_dir": str(cdir),
                "course_code": config.get("course_code", cdir.name),
                "strictness_level": lock["strictness_level"],
                "source_lock_mode": lock["lock_mode"],
                "is_securely_locked": lock["is_securely_locked"],
                "active_count": lock["active_count"],
                "total_primary_count": lock["total_primary_count"],
                "quota_status": lock["quota_status"],
                "notebooklm_enabled": lock["notebooklm_enabled"],
                "notebook_url": lock["notebook_url"],
                "storage_mode": str(config.get("storage_mode") or ""),
                "custom_instructions": {
                    "char_count": inst["char_count"],
                    "max_chars": inst["max_chars"],
                    "hash": inst["hash"],
                    "drift_detected": inst["drift_detected"],
                    "length_mode": inst["length_mode"],
                },
            }
        )
    if getattr(args, "json", False):
        print(json.dumps({"courses": rows}, indent=2, ensure_ascii=False))
        return 0

    style = _resolve_style_from_args(args, cdir_arg or None)
    if not rows:
        banner = ui_style.render_banner("Brightspace Study Sync Status", "No synced course workspaces found.", style)
        body = ui_style.render_table(
            [{"name": "Courses", "status": "warn", "detail": "Run /brightspace-sync or course_sync.py init"}],
            style,
        )
        parts = [p for p in (banner, body, "> Next: Run `/setup` or `course_sync.py init --course CODE` to initialize a course.") if p]
        print(ui_style.sanitize_output("\n\n".join(parts), strip_ansi=bool(style.get("no_color"))))
        return 0

    table_rows: list[dict[str, str]] = []
    for r in rows:
        q = r["quota_status"]
        st_key = "ready" if (r["is_securely_locked"] and q["met"]) else "warn"
        detail = (
            f"{r['strictness_level']} | active {r['active_count']}/{r['total_primary_count']} | "
            f"instructions {r['custom_instructions']['char_count']}/9500"
        )
        table_rows.append({"name": str(r["course_code"]), "status": st_key, "detail": detail})
    banner = ui_style.render_banner("Brightspace Study Sync Status", f"{len(rows)} course workspace(s) checked", style)
    table = ui_style.render_table(table_rows, style)
    needs_nlm_link = any(
        (not r["notebook_url"] or not r["notebooklm_enabled"]) and r["storage_mode"] != "local"
        for r in rows
    )
    has_drift = any(r["custom_instructions"]["drift_detected"] for r in rows)
    if needs_nlm_link:
        footer = "> Next: Run `/setupfull course` to link NotebookLM and enable source locking (or `course_sync.py instructions --course-dir <path> build`)."
    elif has_drift:
        footer = "> Next: Run `course_sync.py instructions --course-dir <path> build --summary --copy` to refresh Configure Chat instructions."
    else:
        footer = "> Next: Run `course_sync.py sources --course-dir <path> list` to inspect or toggle primary sources."
    parts = [p for p in (banner, table, footer if style.get("show_footer", True) else "") if p]
    print(ui_style.sanitize_output("\n\n".join(parts), strip_ansi=bool(style.get("no_color"))))
    return 0


def cmd_strictness(args: argparse.Namespace) -> int:
    """Inspect or change strictness level and rubric quotas with provenance-loss confirmation."""
    course_dir = Path(args.course_dir)
    config, manifest = load_course_state(course_dir)
    updated = migrate_strictness_config(config)

    quotas = dict(updated["rubric_quotas"])
    quota_changed = False
    for flag, key in (
        ("min_base", "min_base_papers"),
        ("min_secondary", "min_secondary_refereed"),
        ("min_total", "min_total_primary"),
    ):
        val = getattr(args, flag, None)
        if val is not None:
            quotas[key] = max(0, int(val))
            quota_changed = True

    target_level = str(getattr(args, "set_level", "") or "").strip()
    if target_level:
        updated, err = set_strictness_level(
            updated,
            target_level,
            provenance_loss_confirmed=bool(getattr(args, "confirm_provenance_loss", False)),
            rubric_quotas=quotas if quota_changed else None,
        )
        if err:
            print(json.dumps({"error": err, "strictness_level": updated.get("strictness_level")}), file=sys.stderr)
            return 2
        save_json_atomic(course_dir / "course_config.json", updated)
    elif quota_changed:
        updated, err = set_strictness_level(
            updated,
            updated["strictness_level"],
            rubric_quotas=quotas,
        )
        if err:
            print(json.dumps({"error": err}), file=sys.stderr)
            return 2
        save_json_atomic(course_dir / "course_config.json", updated)

    result = evaluate_rubric_quotas(updated, manifest)
    result["provenance_loss_confirmed"] = updated["provenance_loss_confirmed"]
    result["source_lock_mode"] = updated["source_lock_mode"]
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def cmd_sources(args: argparse.Namespace) -> int:
    """List or toggle primary sources and smart Drive-aligned source groups."""
    course_dir = Path(args.course_dir)
    config, manifest = load_course_state(course_dir)
    items = manifest.get("items", {})
    subcmd = args.sources_cmd

    if subcmd == "list":
        grouped: dict[str, list[dict[str, Any]]] = {}
        for tid, it in sorted(items.items()):
            grp = resolve_source_group(it)
            grouped.setdefault(grp, []).append(
                {
                    "topic_id": tid,
                    "title": it.get("title", ""),
                    "local_path": it.get("local_path", ""),
                    "active_for_query": bool(it.get("active_for_query")),
                    "is_primary_source": bool(it.get("is_primary_source")),
                    "is_discovery_quarantined": is_discovery_quarantined(it),
                }
            )
        print(json.dumps({"course_dir": str(course_dir), "groups": grouped}, indent=2, ensure_ascii=False))
        return 0

    active = not bool(getattr(args, "inactive", False))
    changed = 0
    if subcmd == "toggle":
        tid = str(args.topic_id).strip()
        if tid not in items:
            print(f"Unknown topic_id: {tid}", file=sys.stderr)
            return 1
        item = items[tid]
        if active:
            ok, reason = is_item_nlm_supported(item)
            if not ok:
                print(reason, file=sys.stderr)
                return 2
        if item.get("active_for_query") != active:
            item["active_for_query"] = active
            changed += 1
    elif subcmd == "group-toggle":
        group = str(args.group).strip()
        for it in items.values():
            if resolve_source_group(it) != group and str(it.get("category") or "") != group:
                continue
            if active:
                ok, _ = is_item_nlm_supported(it)
                if not ok:
                    continue
            if it.get("active_for_query") != active:
                it["active_for_query"] = active
                changed += 1

    if changed > 0:
        manifest["updated_at"] = utc_now_iso()
        save_json_atomic(course_dir / "manifest.json", manifest)
        nlm_cfg = config.setdefault("sync", {}).setdefault("notebooklm", {})
        if nlm_cfg.get("enabled"):
            nlm_cfg["sources_dirty_chat_reset_needed"] = True
            save_json_atomic(course_dir / "course_config.json", config)
    print(json.dumps({"changed": changed, "active": active}, indent=2))
    return 0


def cmd_instructions(args: argparse.Namespace) -> int:
    """Build or check status of <=9,500-char Configure Chat custom instructions."""
    course_dir = Path(args.course_dir)
    mode = str(getattr(args, "mode", "private_course") or "private_course")
    length_mode = getattr(args, "length_mode", None) or None
    if args.instructions_cmd == "status":
        bundle = build_custom_instructions_bundle(
            course_dir, max_chars=MAX_CUSTOM_INSTRUCTIONS_CHARS, mode=mode, length_mode=length_mode
        )
        meta = {k: v for k, v in bundle.items() if k != "instructions"}
        print(json.dumps(meta, indent=2, ensure_ascii=False))
        return 0

    bundle = write_custom_instructions_file(
        course_dir,
        max_chars=MAX_CUSTOM_INSTRUCTIONS_CHARS,
        mode=mode,
        length_mode=length_mode,
        mark_synced=bool(getattr(args, "mark_synced", False)),
    )
    out = dict(bundle)
    if getattr(args, "summary", False):
        try:
            config, manifest = load_course_state(course_dir)
        except FileNotFoundError:
            cfg_path = course_dir / "course_config.json"
            man_path = course_dir / "manifest.json"
            config = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.is_file() else {}
            manifest = json.loads(man_path.read_text(encoding="utf-8")) if man_path.is_file() else {}
        notebook_summary = build_notebook_summary(config, bundle["hash"], manifest)
        out["notebook_summary"] = notebook_summary
        out["summary_hash_short"] = bundle["hash"][:8]
        copied = _copy_clipboard_best_effort(notebook_summary) if getattr(args, "copy", False) else False
    else:
        copied = _copy_clipboard_best_effort(bundle["instructions"]) if getattr(args, "copy", False) else False
    out["copied_to_clipboard"] = copied
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


def cmd_studio(args: argparse.Namespace) -> int:
    """List or safely read files under notes/study-sets/ (path-traversal and size capped)."""
    course_dir = Path(args.course_dir).expanduser().resolve()
    study_sets_root = (course_dir / "notes" / "study-sets").resolve()
    viewable_exts = {".md", ".txt", ".csv", ".json", ".html"}
    max_bytes = 120_000

    if args.studio_cmd == "list":
        outputs: list[dict[str, Any]] = []
        if study_sets_root.is_dir():
            for p in sorted(study_sets_root.rglob("*")):
                if p.is_file() and p.suffix.lower() in viewable_exts:
                    outputs.append(
                        {
                            "rel_path": p.relative_to(course_dir).as_posix(),
                            "size_bytes": p.stat().st_size,
                        }
                    )
        print(json.dumps({"course_dir": str(course_dir), "outputs": outputs}, indent=2))
        return 0

    rel = str(args.rel_path).strip()
    target = (course_dir / rel).resolve()
    if not target.is_relative_to(study_sets_root):
        print("Refusing to read outside notes/study-sets/.", file=sys.stderr)
        return 2
    if not target.is_file():
        print(f"Studio output not found: {rel}", file=sys.stderr)
        return 1
    raw = target.read_bytes()
    truncated = len(raw) > max_bytes
    print(
        json.dumps(
            {
                "rel_path": rel,
                "truncated": truncated,
                "content": raw[:max_bytes].decode("utf-8", errors="replace"),
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


def cmd_retrieve_plan(args: argparse.Namespace) -> int:
    """Build mandatory Retrieve Full-Text PDF verification and retrieval plan."""
    course_dir = Path(args.course_dir)
    (course_dir / "sources" / "01-Base-Papers").mkdir(parents=True, exist_ok=True)
    (course_dir / "sources" / "02-Secondary-Sources").mkdir(parents=True, exist_ok=True)
    src = str(getattr(args, "input_file", "") or getattr(args, "text", "") or "").strip()
    if not src:
        print("Provide --input-file or --text.", file=sys.stderr)
        return 1
    plan = build_retrieve_plan(
        course_dir,
        src,
        offline=bool(getattr(args, "offline", False)),
        email=str(getattr(args, "email", "") or "").strip() or None,
    )
    print(json.dumps(plan, indent=2, ensure_ascii=False))
    return 0


def cmd_deep_research(args: argparse.Namespace) -> int:
    """Run selective 3-tier Deep Research router with quarantined storage."""
    course_dir = Path(args.course_dir)
    result = run_deep_research(
        course_dir,
        args.topic,
        tier=args.tier,
        confirm_paid_api=bool(getattr(args, "confirm_paid_api", False)),
        poll_timeout=int(getattr(args, "poll_timeout", 180)),
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def cmd_config(args: argparse.Namespace) -> int:
    """Inspect or update workflow_mode and storage_mode in course_config.json."""
    course_dir = Path(args.course_dir).expanduser()
    config_path = course_dir / "course_config.json"
    if not config_path.is_file():
        raise FileNotFoundError(f"Missing course_config.json in {course_dir}")
    config = json.loads(config_path.read_text(encoding="utf-8"))
    wf_mode = str(getattr(args, "workflow_mode", "") or "").strip()
    st_mode = str(getattr(args, "storage_mode", "") or "").strip()
    changed = False
    if wf_mode:
        config["workflow_mode"] = wf_mode
        changed = True
    elif "workflow_mode" not in config:
        config["workflow_mode"] = "antigravity_default"
    if st_mode:
        config["storage_mode"] = st_mode
        changed = True
    elif "storage_mode" not in config:
        config["storage_mode"] = "google_drive"
    if changed:
        save_json_atomic(config_path, config)
    print(
        json.dumps(
            {
                "course_dir": str(course_dir),
                "workflow_mode": config["workflow_mode"],
                "storage_mode": config["storage_mode"],
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


def _resolve_anki_strictness(strictness_arg: str, course_dir_arg: str) -> str:
    if strictness_arg:
        return strictness_arg
    if course_dir_arg:
        cfg_path = Path(course_dir_arg).expanduser() / "course_config.json"
        if cfg_path.is_file():
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            migrated = migrate_strictness_config(cfg)
            return str(migrated["strictness_level"])
    return "level_1_open"


def cmd_anki(args: argparse.Namespace) -> int:
    """Push cards or image occlusion notes to Anki via AnkiConnect."""
    strictness = _resolve_anki_strictness(
        str(getattr(args, "strictness", "") or "").strip(),
        str(getattr(args, "course_dir", "") or "").strip(),
    )
    try:
        if args.anki_cmd == "push":
            cards = _load_cards_json(args.input)
            result = push_notes_to_anki(
                cards,
                deck=args.deck,
                notetype=args.notetype,
                strictness_level=strictness,
                url=args.url,
            )
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return 0
        if args.anki_cmd == "occlude":
            boxes_arg = str(args.boxes)
            boxes_path = Path(boxes_arg).expanduser()
            boxes_raw = boxes_path.read_text(encoding="utf-8") if boxes_path.is_file() else boxes_arg
            parsed_boxes = json.loads(boxes_raw)
            if isinstance(parsed_boxes, dict) and isinstance(parsed_boxes.get("boxes"), list):
                boxes = parsed_boxes["boxes"]
            elif isinstance(parsed_boxes, list):
                boxes = parsed_boxes
            else:
                raise ValueError("Boxes must be a JSON list of box objects.")
            result = push_image_occlusion(
                args.image,
                boxes,
                deck=args.deck,
                header=args.header,
                source=args.source,
                strictness_level=strictness,
                url=args.url,
            )
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return 0
    except Exception as exc:
        print(f"Anki {args.anki_cmd} failed: {exc}", file=sys.stderr)
        return 1
    return 1


def cmd_sync(args: argparse.Namespace) -> int:
    """Extract a TOC zip handoff locally and emit a Gemini Web sync prompt."""
    course_dir = Path(args.course_dir).expanduser().resolve()
    zip_path = Path(args.toc_zip_handoff).expanduser().resolve()
    if not zip_path.is_file():
        print(f"Zip file not found: {zip_path}", file=sys.stderr)
        return 1
    extract_dir_arg = str(getattr(args, "extract_dir", "") or "").strip()
    extract_root = (
        Path(extract_dir_arg).expanduser().resolve()
        if extract_dir_arg
        else (course_dir / ".sync_staging" / "toc_unzipped").resolve()
    )
    extract_root.mkdir(parents=True, exist_ok=True)

    extracted_count = 0
    oversized_files: list[dict[str, Any]] = []
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            raw_name = member.filename.replace("\\", "/")
            parts = [p for p in raw_name.split("/") if p]
            if raw_name.startswith("/") or ".." in parts or (parts and ":" in parts[0]):
                raise ValueError(f"Unsafe zip entry path: {member.filename}")
            if stat.S_ISLNK((member.external_attr >> 16) & 0o170000):
                raise ValueError(f"Unsafe zip symlink entry: {member.filename}")
            target = (extract_root / raw_name).resolve()
            if not target.is_relative_to(extract_root):
                raise ValueError(f"Zip entry escapes extract_dir: {member.filename}")
            if member.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(member, "r") as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            extracted_count += 1
            size_bytes = target.stat().st_size
            if size_bytes > GEMINI_DRIVE_MAX_BYTES:
                oversized_files.append(
                    {
                        "rel_path": target.relative_to(extract_root).as_posix(),
                        "size_bytes": size_bytes,
                        "size_mb": round(size_bytes / (1024 * 1024), 2),
                    }
                )

    prompt_lines = [
        f"Course TOC zip extracted locally to: {extract_root}",
        f"Extracted files: {extracted_count}",
        "",
        "Organize these extracted files into the course workspace categories and sync eligible primary sources to NotebookLM.",
    ]
    if oversized_files:
        prompt_lines.append("")
        prompt_lines.append(
            f"Oversized files exceeding {GEMINI_DRIVE_MAX_BYTES // (1024 * 1024)} MB (handle locally instead of Gemini Drive upload):"
        )
        for item in oversized_files:
            prompt_lines.append(f"- {item['rel_path']} ({item['size_mb']} MB)")
    handoff_prompt = "\n".join(prompt_lines)
    copied = _copy_clipboard_best_effort(handoff_prompt) if getattr(args, "copy", False) else False
    print(
        json.dumps(
            {
                "extracted_count": extracted_count,
                "extract_dir": str(extract_root),
                "oversized_files": oversized_files,
                "handoff_prompt": handoff_prompt,
                "copied_to_clipboard": copied,
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


def _cli_style_flags(args: argparse.Namespace) -> dict[str, Any]:
    return {
        "style": getattr(args, "style", None),
        "compact": bool(getattr(args, "compact", False)),
        "plain": bool(getattr(args, "plain", False)),
        "no_color": bool(getattr(args, "no_color", False)),
    }


def _resolve_style_from_args(args: argparse.Namespace, workspace_dir: str | Path | None = None) -> dict[str, Any]:
    ws = workspace_dir or getattr(args, "workspace_dir", None) or getattr(args, "course_dir", None) or None
    return ui_style.load_style(cli_flags=_cli_style_flags(args), workspace_dir=ws)


def _style_target_path(args: argparse.Namespace) -> tuple[Path, str]:
    use_ws = bool(getattr(args, "workspace", False))
    if use_ws:
        ws_dir = Path(str(getattr(args, "workspace_dir", "") or ".")).expanduser()
        return ws_dir / ".brightspace-sync" / "style.json", "workspace"
    return ui_style.get_personal_config_path(), "global"


def cmd_style(args: argparse.Namespace) -> int:
    """Inspect or manage personal and workspace style overlays."""
    subcmd = getattr(args, "style_cmd", "show")
    ws_dir = getattr(args, "workspace_dir", None) or None
    if subcmd == "show":
        style = _resolve_style_from_args(args, ws_dir)
        if getattr(args, "json", False):
            print(json.dumps(style, indent=2, ensure_ascii=False))
            return 0
        banner = ui_style.render_banner(
            "Brightspace Study Sync Style",
            f"Preset: {style['preset']} | Density: {style['density']} | Glyphs: {style['resolved_glyph_mode']}",
            style,
        )
        rows = [
            {"name": "Personal Overlay", "status": "ready" if ui_style.get_personal_config_path().is_file() else "not_installed", "detail": str(ui_style.get_personal_config_path())},
            {"name": "Panel Accent", "status": "ready", "detail": str(style.get("panel", {}).get("accent_hex", "#1A73E8"))},
            {"name": "Built-in Mascot", "status": "ready" if style.get("mascot") else "disabled", "detail": f"{len(style.get('mascot') or [])} line(s)"},
        ]
        table = ui_style.render_table(rows, style)
        footer = "> Next: Run `course_sync.py style preset <cat_compact|minimal|plain> --global` or `style set panel.accent_hex #1A73E8 --global`."
        parts = [p for p in (banner, table, footer if style.get("show_footer", True) else "") if p]
        print(ui_style.sanitize_output("\n\n".join(parts), strip_ansi=bool(style.get("no_color"))))
        return 0

    target_path, scope = _style_target_path(args)
    if subcmd == "init":
        if target_path.is_file():
            existing = json.loads(target_path.read_text(encoding="utf-8"))
        else:
            existing = {
                "schema_version": 1,
                "preset": "cat_compact",
                "density": "standard",
                "glyph_mode": "auto",
                "panel": {"accent_hex": "#1A73E8", "show_mascot_badge": True},
            }
            save_json_atomic(target_path, existing)
        print(f"Initialized {scope} style config at {target_path}", file=sys.stderr)
        if getattr(args, "json", False):
            print(json.dumps({"scope": scope, "path": str(target_path), "style": existing}, indent=2))
        else:
            print(str(target_path))
        return 0

    if subcmd == "set":
        current: dict[str, Any] = {}
        if target_path.is_file():
            try:
                current = json.loads(target_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                current = {}
        try:
            updated = ui_style.set_nested_key(current, args.key, args.value)
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
        save_json_atomic(target_path, updated)
        print(f"Updated {args.key} in {target_path}", file=sys.stderr)
        if getattr(args, "json", False):
            print(json.dumps({"scope": scope, "path": str(target_path), "style": updated}, indent=2))
        else:
            print(f"{args.key}={args.value}")
        return 0

    if subcmd == "preset":
        if args.name not in ui_style.PRESETS:
            print(f"Unknown preset: {args.name}", file=sys.stderr)
            return 2
        current = {}
        if target_path.is_file():
            try:
                current = json.loads(target_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                current = {}
        current["preset"] = args.name
        save_json_atomic(target_path, current)
        print(f"Set preset={args.name} in {target_path}", file=sys.stderr)
        if getattr(args, "json", False):
            print(json.dumps({"scope": scope, "path": str(target_path), "preset": args.name}, indent=2))
        else:
            print(args.name)
        return 0

    if subcmd == "reset":
        if target_path.is_file():
            target_path.unlink()
            print(f"Removed {scope} style config: {target_path}", file=sys.stderr)
        else:
            print(f"No {scope} style config to remove at {target_path}", file=sys.stderr)
        if getattr(args, "json", False):
            print(json.dumps({"scope": scope, "path": str(target_path), "reset": True}, indent=2))
        else:
            print("reset")
        return 0

    return 1


def probe_local_bridge(port: int = 9494, timeout: float = 0.3) -> dict[str, Any]:
    """Non-blocking loopback health probe for the optional FxckMcp local bridge."""
    token_present = (Path.home() / ".fxckmcp" / "token").is_file()
    available = False
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=timeout) as resp:
            status_code = getattr(resp, "status", 200)
            available = 200 <= int(status_code) < 400
    except Exception:
        available = False
    return {
        "available": available,
        "port": port,
        "token_present": token_present,
    }


def cmd_setup_check(args: argparse.Namespace) -> int:
    """Emit deterministic setup status table for /setup."""
    style = _resolve_style_from_args(args, getattr(args, "workspace_dir", None))
    profile = load_user_profile()
    plugins_dir = Path.home() / ".gemini" / "config" / "plugins"
    prof_root = str(profile.get("courses_root") or "").strip()
    resolved_courses = _resolve_courses_root_cli(profile=profile)
    courses_detail = str(resolved_courses) if prof_root else f"{resolved_courses} (default)"
    rows: list[dict[str, str]] = [
        {"name": "Python CLI", "status": "ready", "detail": f"Python {sys.version_info.major}.{sys.version_info.minor}"},
        {"name": "Courses Folder", "status": "ready" if resolved_courses.is_dir() else "warn", "detail": courses_detail},
        {"name": "Google Drive Profile", "status": "ready" if profile.get("drive_folder_id") else "warn", "detail": str(profile.get("drive_folder_name") or profile.get("drive_folder_id") or "No root folder saved yet")},
        {"name": "NotebookLM Default", "status": "ready" if profile.get("default_notebooklm_enabled", profile.get("notebooklm_enabled")) else "warn", "detail": f"Lock mode: {profile.get('default_lock_mode', profile.get('lock_mode', 'local_only'))}"},
        {"name": "Display Theme", "status": "ready", "detail": f"Preset {style['preset']} (accent {style['panel']['accent_hex']})"},
        {"name": "Usage Monitor", "status": "ready" if (plugins_dir / "usage-monitor").is_dir() else "not_installed", "detail": "Sidebar quota & context monitor"},
        {"name": "agy-fast", "status": "ready" if (plugins_dir / "agy-fast").is_dir() else "not_installed", "detail": "Batched search, read, and edit helper"},
        {"name": "Notion Plugin", "status": "ready" if (plugins_dir / "notion").is_dir() else "not_installed", "detail": "Optional Master Semester Hub"},
        {"name": "Ponytail", "status": "ready" if (plugins_dir / "ponytail").is_dir() else "not_installed", "detail": "Optional /ponytail and /ponytail-review"},
    ]
    bridge = probe_local_bridge()
    rows.append(
        {
            "name": "Local Bridge (FxckMcp)",
            "status": "ready" if bridge["available"] else "not_installed",
            "detail": (
                "127.0.0.1:9494 live for Gemini Web"
                if bridge["available"]
                else "Optional 24/7 local PC bridge for Gemini Web (see docs/FXCKMCP_BRIDGE.md)"
            ),
        }
    )
    if getattr(args, "json", False):
        print(json.dumps({"style": style["preset"], "items": rows}, indent=2, ensure_ascii=False))
        return 0
    banner = ui_style.render_banner("Brightspace Study Sync Setup", "Environment and companion plugin check", style)
    table = ui_style.render_table(rows, style)
    footer = "> Next: Switch display style (Default, Compact, or Plain Mode), or link a course when ready."
    parts = [p for p in (banner, table, footer if style.get("show_footer", True) else "") if p]
    print(ui_style.sanitize_output("\n\n".join(parts), strip_ansi=bool(style.get("no_color"))))
    return 0


def cmd_extensions(args: argparse.Namespace) -> int:
    sub_argv = [args.ext_cmd]
    if args.ext_cmd == "list":
        if args.course_dir:
            sub_argv.extend(["--course-dir", args.course_dir])
        if getattr(args, "json", False):
            sub_argv.append("--json")
    elif args.ext_cmd == "validate":
        sub_argv.append(args.path)
        if getattr(args, "json", False):
            sub_argv.append("--json")
    elif args.ext_cmd == "validate-all":
        if getattr(args, "json", False):
            sub_argv.append("--json")
    elif args.ext_cmd in ("enable", "disable"):
        sub_argv.append(args.ext_id)
        if args.course_dir:
            sub_argv.extend(["--course-dir", args.course_dir])
    elif args.ext_cmd == "run":
        sub_argv.extend([args.ext_id, args.cmd_name])
        fwd = list(args.args or [])
        if fwd:
            sub_argv.extend(["--", *fwd])
    return extension_registry.main(sub_argv)


def build_parser() -> argparse.ArgumentParser:
    style_parent = argparse.ArgumentParser(add_help=False)
    style_parent.add_argument("--style", default=argparse.SUPPRESS, choices=sorted(ui_style.PRESETS), help="Style preset override.")
    style_parent.add_argument("--compact", action="store_true", default=argparse.SUPPRESS, help="Compact output density.")
    style_parent.add_argument("--plain", action="store_true", default=argparse.SUPPRESS, help="Plain ASCII output without color.")
    style_parent.add_argument("--no-color", action="store_true", default=argparse.SUPPRESS, help="Disable ANSI color sequences.")
    style_parent.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="Emit structured JSON.")

    parser = argparse.ArgumentParser(
        description="Manage isolated Brightspace study workspaces and sync plans."
    )
    parser.add_argument("--style", default=None, choices=sorted(ui_style.PRESETS), help="Style preset override.")
    parser.add_argument("--compact", action="store_true", help="Compact output density.")
    parser.add_argument("--plain", action="store_true", help="Plain ASCII output without color.")
    parser.add_argument("--no-color", action="store_true", help="Disable ANSI color sequences.")
    parser.add_argument("--json", action="store_true", help="Emit structured JSON.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Initialize a course workspace directory.")
    p_init.add_argument("--course", required=True, help="Course code (e.g. ENG201).")
    p_init.add_argument("--title", default="", help="Course title.")
    p_init.add_argument("--url", default="", help="Brightspace course URL.")
    p_init.add_argument("--org-unit-id", default="", help="Brightspace org unit ID.")
    p_init.add_argument("--root", default="", help="Courses root directory.")
    p_init.add_argument("--workflow-mode", default="", choices=VALID_WORKFLOW_MODES, help="Workflow mode.")
    p_init.add_argument("--storage-mode", default="", choices=VALID_STORAGE_MODES, help="Storage mode.")

    p_ingest = sub.add_parser("ingest", help="Ingest TOC JSON or unzipped TOC directory and downloaded/HTML files.")
    p_ingest.add_argument("--course-dir", required=True, help="Path to course workspace.")
    p_ingest.add_argument("--toc", default="", help="Path to TOC JSON file.")
    p_ingest.add_argument("--from-dir", default="", help="Unzipped Brightspace TOC folder (fallback when toc.json is absent).")
    p_ingest.add_argument("--downloads-dir", default="", help="Directory of downloaded files.")
    p_ingest.add_argument("--html-dir", default="", help="Directory of saved HTML pages.")
    p_ingest.add_argument("--include-videos", action="store_true", help="Archive raw video files instead of bookmarking.")
    p_ingest.add_argument("--keep-raw-html-zips", action="store_true", help="Keep .html.zip archives as raw downloads instead of extracting Markdown.")
    p_ingest.add_argument("--dry-run", action="store_true", help="Preview actions without writing.")

    p_screen = sub.add_parser("screen-toc", help="Run Screen 1 pre-download audit on toc.json.")
    p_screen.add_argument("--course-dir", required=True, help="Path to course workspace.")
    p_screen.add_argument("--toc", required=True, help="Path to TOC JSON file.")
    p_screen.add_argument("--include-videos", action="store_true", help="Count raw videos as downloadable.")
    p_screen.add_argument("--table", action="store_true", help="Print single-line summary instead of JSON.")

    p_plan = sub.add_parser("sync-plan", help="Generate pending sync plan JSON.")
    p_plan.add_argument("--course-dir", required=True, help="Path to course workspace.")
    p_plan.add_argument(
        "--target", required=True, choices=["google_drive", "notebooklm"], help="Sync target."
    )

    p_mark = sub.add_parser("mark-synced", help="Mark a topic synced or removed for a target.")
    p_mark.add_argument("--course-dir", required=True, help="Path to course workspace.")
    p_mark.add_argument(
        "--target", required=True, choices=["google_drive", "notebooklm", "notion"], help="Sync target."
    )
    p_mark.add_argument("--topic-id", default="", help="Manifest topic_id.")
    p_mark.add_argument("--remote-id", default="", help="Remote file/source/page ID.")
    p_mark.add_argument("--batch-json", default="", help="JSON file of [{topic_id, remote_id, removed}] updates, or '-' for stdin.")
    p_mark.add_argument("--removed", action="store_true", help="Clear synced state after deleting remote source.")
    p_mark.add_argument("--clear-chat-reset", action="store_true", help="Clear sources_dirty_chat_reset_needed flag.")
    p_mark.add_argument("--course-page-id", default="", help="Notion course page ID to persist in course_config.json.")
    p_mark.add_argument("--course-page-url", default="", help="Notion course page URL to persist in course_config.json.")

    p_nplan = sub.add_parser("notion-plan", help="Generate single-course or semester-wide Notion Hub sync payload.")
    p_nplan.add_argument("--course-dir", default="", help="Optional single course workspace path.")
    p_nplan.add_argument("--courses-root", default="", help="Root directory containing synced course folders.")
    p_nplan.add_argument("--include-synced", action="store_true", help="Include already-synced assessments.")

    p_drive = sub.add_parser("drive-upload", help="Upload pending files to Google Drive with resume and rate-limit backoff.")
    p_drive.add_argument("--course-dir", required=True, help="Path to course workspace.")
    p_drive.add_argument("--folder-id", default="", help="Override sync.google_drive.folder_id.")
    p_drive.add_argument("--dry-run", action="store_true", help="Preview Drive resume/upload counts without uploading.")
    p_drive.add_argument("--max-retries", type=int, default=3, help="Max 403/429 retries per file.")
    p_drive.add_argument("--retry-delays", default="5,15,30", help="Comma-separated retry sleep seconds.")
    p_drive.add_argument("--gdrive-bin", default="gdrive", help="Path or name of gdrive CLI binary.")

    p_report = sub.add_parser("report", help="Regenerate sync_report.md, COURSE_INDEX.md, and summaries.")
    p_report.add_argument("--course-dir", required=True, help="Path to course workspace.")

    p_bundle = sub.add_parser("bundle-nlm", help="Consolidate extracted pages by module under NotebookLM cap.")
    p_bundle.add_argument("--course-dir", required=True, help="Path to course workspace.")
    p_bundle.add_argument("--max-sources", type=int, default=RECOMMENDED_MAX_NLM_SOURCES, help="Target max sources.")

    p_dead = sub.add_parser("export-deadlines", help="Write DEADLINES.md and course.ics.")
    p_dead.add_argument("--course-dir", required=True, help="Path to course workspace.")
    p_dead.add_argument("--toc", default="", help="Optional TOC JSON path.")
    p_dead.add_argument("--events", default="", help="Optional calendar/dropbox events JSON path.")

    p_prof_init = sub.add_parser("profile-init", help="Save personal onboarding preferences.")
    p_prof_init.add_argument("--name", default="", help="Display name.")
    p_prof_init.add_argument("--root", default="", help="Default courses root directory.")
    p_prof_init.add_argument("--study-style", default="", choices=sorted(STUDY_STYLES) + [""], help="Study style.")
    p_prof_init.add_argument("--drive-enabled", action="store_true", default=None, help="Enable Drive by default.")
    p_prof_init.add_argument("--drive-folder-id", default="", help="Root Google Drive study folder ID.")
    p_prof_init.add_argument("--drive-folder-name", default="", help="Root Google Drive study folder name.")
    p_prof_init.add_argument("--notebooklm-enabled", action="store_true", default=None, help="Enable NotebookLM by default.")
    p_prof_init.add_argument("--lock-mode", default="", choices=sorted(LOCK_MODES) + [""], help="Default lock mode.")
    p_prof_init.add_argument("--include-videos", action="store_true", default=None, help="Download raw videos by default.")
    p_prof_init.add_argument("--notion-enabled", action="store_true", default=None, help="Enable Notion Master Hub by default.")
    p_prof_init.add_argument("--notion-hub-id", default="", help="Master Notion Semester Hub page ID.")
    p_prof_init.add_argument("--notion-hub-url", default="", help="Master Notion Semester Hub URL.")
    p_prof_init.add_argument("--notion-courses-ds-id", default="", help="Notion Courses data source ID.")
    p_prof_init.add_argument("--notion-modules-ds-id", default="", help="Notion Modules data source ID.")
    p_prof_init.add_argument("--notion-deadlines-ds-id", default="", help="Notion Assessments & Deadlines data source ID.")
    p_prof_init.add_argument("--notion-theme", default="", choices=sorted(NOTION_THEMES) + [""], help="Notion Hub theme preset.")
    p_prof_init.add_argument("--notion-term", default="", help="Semester term label for Notion Hub.")

    sub.add_parser("profile-show", help="Show saved user profile.")

    p_usage = sub.add_parser("record-nlm-usage", help="Cache NotebookLM get_usage percentages.")
    p_usage.add_argument("--course-dir", required=True, help="Path to course workspace.")
    p_usage.add_argument("--five-hour", type=float, required=True, help="5-hour used percent (0-100).")
    p_usage.add_argument("--weekly", type=float, required=True, help="Weekly used percent (0-100).")
    p_usage.add_argument("--resets-at", default="", help="Optional ISO reset timestamp.")
    p_usage.add_argument("--all-courses", action="store_true", help="Apply to sibling course workspaces too.")

    p_status = sub.add_parser("status", parents=[style_parent], help="Show workspace strictness, source lock, and instructions status.")
    p_status.add_argument("--course-dir", default="", help="Optional single course workspace path.")
    p_status.add_argument("--courses-root", default="", help="Optional courses root directory.")

    p_strict = sub.add_parser("strictness", help="Inspect or change 3-level strictness and rubric quotas.")
    p_strict.add_argument("--course-dir", required=True, help="Path to course workspace.")
    p_strict.add_argument("--set", dest="set_level", default="", choices=list(STRICTNESS_LEVELS) + [""], help="Target strictness level.")
    p_strict.add_argument("--confirm-provenance-loss", action="store_true", help="Required confirmation when leaving level_3_locked.")
    p_strict.add_argument("--min-base", type=int, default=None, help="Minimum base papers in 01-Base-Papers.")
    p_strict.add_argument("--min-secondary", type=int, default=None, help="Minimum secondary refereed papers in 02-Secondary-Sources.")
    p_strict.add_argument("--min-total", type=int, default=None, help="Minimum total active primary sources.")

    p_src = sub.add_parser("sources", help="List or toggle primary sources and source groups.")
    p_src.add_argument("--course-dir", required=True, help="Path to course workspace.")
    src_sub = p_src.add_subparsers(dest="sources_cmd", required=True)
    src_sub.add_parser("list", help="List grouped sources.")
    p_stog = src_sub.add_parser("toggle", help="Toggle one topic_id active_for_query.")
    p_stog.add_argument("--topic-id", required=True, help="Manifest topic_id.")
    p_stog.add_argument("--inactive", action="store_true", help="Set active_for_query=false instead of true.")
    p_gtog = src_sub.add_parser("group-toggle", help="Bulk toggle sources by smart group.")
    p_gtog.add_argument("--group", required=True, help="Group or category name.")
    p_gtog.add_argument("--inactive", action="store_true", help="Set active_for_query=false instead of true.")

    p_inst = sub.add_parser("instructions", help="Build or check Configure Chat custom instructions.")
    p_inst.add_argument("--course-dir", required=True, help="Path to course workspace.")
    inst_sub = p_inst.add_subparsers(dest="instructions_cmd", required=True)
    for cname in ("build", "status"):
        sub_p = inst_sub.add_parser(cname, help=f"{cname.title()} custom instructions.")
        sub_p.add_argument("--mode", default="private_course", choices=list(INSTRUCTION_MODES))
        sub_p.add_argument("--length-mode", default="", choices=list(VALID_LENGTH_MODES) + [""])
        if cname == "build":
            sub_p.add_argument("--mark-synced", action="store_true", help="Record custom_instructions_synced_at.")
            sub_p.add_argument("--copy", action="store_true", help="Best-effort copy to clipboard.")
            sub_p.add_argument("--summary", action="store_true", help="Also build NotebookLM custom notebook summary.")

    p_studio = sub.add_parser("studio", help="List or read exported Studio files safely.")
    p_studio.add_argument("--course-dir", required=True, help="Path to course workspace.")
    st_sub = p_studio.add_subparsers(dest="studio_cmd", required=True)
    st_sub.add_parser("list", help="List viewable outputs under notes/study-sets/.")
    p_stread = st_sub.add_parser("read", help="Read one Studio output file safely.")
    p_stread.add_argument("--rel-path", required=True, help="Relative path under notes/study-sets/.")

    p_ret = sub.add_parser("retrieve-plan", help="Verify references and plan full-text PDF retrieval.")
    p_ret.add_argument("--course-dir", required=True, help="Path to course workspace.")
    p_ret.add_argument("--input-file", default="", help="Draft/text file containing candidate references.")
    p_ret.add_argument("--text", default="", help="Inline text/DOI containing candidate references.")
    p_ret.add_argument("--offline", action="store_true", help="Skip live CrossRef/OpenAlex/Unpaywall network lookups.")
    p_ret.add_argument("--email", default="", help="Optional contact email for Unpaywall polite pool.")

    p_dr = sub.add_parser("deep-research", help="Selective 3-tier Gemini Deep Research router.")
    p_dr.add_argument("--course-dir", required=True, help="Path to course workspace.")
    p_dr.add_argument("--topic", required=True, help="Discovery topic.")
    p_dr.add_argument("--tier", default="tier_1_consumer", choices=list(DEEP_RESEARCH_TIERS))
    p_dr.add_argument("--confirm-paid-api", action="store_true", help="Required to execute paid tier_2_api HTTP calls.")
    p_dr.add_argument("--poll-timeout", type=int, default=180, help="Interactions polling timeout in seconds.")

    p_cfg = sub.add_parser("config", help="Inspect or update workflow_mode and storage_mode.")
    p_cfg.add_argument("--course-dir", required=True, help="Path to course workspace.")
    p_cfg.add_argument("--workflow-mode", default="", choices=VALID_WORKFLOW_MODES, help="Workflow mode.")
    p_cfg.add_argument("--storage-mode", default="", choices=VALID_STORAGE_MODES, help="Storage mode.")

    p_anki = sub.add_parser("anki", help="Push flashcards or image occlusion notes via AnkiConnect.")
    anki_sub = p_anki.add_subparsers(dest="anki_cmd", required=True)
    p_apush = anki_sub.add_parser("push", help="Push cards JSON to Anki.")
    p_apush.add_argument("--course-dir", default="", help="Optional course workspace for strictness lookup.")
    p_apush.add_argument("-i", "--input", required=True, help="Path to cards JSON file.")
    p_apush.add_argument("--deck", default="Default", help="Target Anki deck.")
    p_apush.add_argument("--notetype", default=DEFAULT_NOTETYPE, help="Anki note type.")
    p_apush.add_argument("--strictness", default="", choices=STRICTNESS_LEVELS, help="Strictness level override.")
    p_apush.add_argument("--url", default=ANKICONNECT_URL, help="AnkiConnect URL.")

    p_aocc = anki_sub.add_parser("occlude", help="Push an Image Occlusion note to Anki.")
    p_aocc.add_argument("--course-dir", default="", help="Optional course workspace for strictness lookup.")
    p_aocc.add_argument("-i", "--image", required=True, help="Path to image file.")
    p_aocc.add_argument("--boxes", required=True, help="JSON string or file path of occlusion boxes.")
    p_aocc.add_argument("--deck", default="Default", help="Target Anki deck.")
    p_aocc.add_argument("--header", default="", help="Card header text.")
    p_aocc.add_argument("--source", default="", help="Source citation text.")
    p_aocc.add_argument("--strictness", default="", choices=STRICTNESS_LEVELS, help="Strictness level override.")
    p_aocc.add_argument("--url", default=ANKICONNECT_URL, help="AnkiConnect URL.")

    p_sync = sub.add_parser("sync", help="Extract a TOC zip handoff locally and emit a Gemini Web prompt.")
    p_sync.add_argument("--course-dir", required=True, help="Path to course workspace.")
    p_sync.add_argument("--toc-zip-handoff", required=True, help="Path to TOC zip file.")
    p_sync.add_argument("--extract-dir", default="", help="Optional extraction directory.")
    p_sync.add_argument("--copy", action="store_true", help="Best-effort copy handoff prompt to clipboard.")

    p_setup = sub.add_parser("setup-check", parents=[style_parent], help="Show deterministic setup status table.")
    p_setup.add_argument("--workspace-dir", default="", help="Optional active workspace directory.")

    p_style = sub.add_parser("style", parents=[style_parent], help="Inspect or configure dual-track CLI and panel styling.")
    style_sub = p_style.add_subparsers(dest="style_cmd", required=True)
    for cname in ("show", "init", "reset"):
        sp = style_sub.add_parser(cname, parents=[style_parent], help=f"{cname.title()} style configuration.")
        sp.add_argument("--global", dest="use_global", action="store_true", help="Target persistent personal config outside Git.")
        sp.add_argument("--workspace", action="store_true", help="Target workspace .brightspace-sync/style.json.")
        sp.add_argument("--workspace-dir", default="", help="Optional workspace directory.")
    sp_set = style_sub.add_parser("set", parents=[style_parent], help="Set a dotted style key.")
    sp_set.add_argument("key", help="Dotted style key (e.g. panel.accent_hex).")
    sp_set.add_argument("value", help="Value to set.")
    sp_set.add_argument("--global", dest="use_global", action="store_true", help="Target persistent personal config outside Git.")
    sp_set.add_argument("--workspace", action="store_true", help="Target workspace .brightspace-sync/style.json.")
    sp_set.add_argument("--workspace-dir", default="", help="Optional workspace directory.")
    sp_preset = style_sub.add_parser("preset", parents=[style_parent], help="Select a named style preset.")
    sp_preset.add_argument("name", choices=sorted(ui_style.PRESETS), help="Preset name.")
    sp_preset.add_argument("--global", dest="use_global", action="store_true", help="Target persistent personal config outside Git.")
    sp_preset.add_argument("--workspace", action="store_true", help="Target workspace .brightspace-sync/style.json.")
    sp_preset.add_argument("--workspace-dir", default="", help="Optional workspace directory.")

    p_ext = sub.add_parser("extensions", help="Manage declarative BSS extensions.")
    ext_sub = p_ext.add_subparsers(dest="ext_cmd", required=True)
    p_elist = ext_sub.add_parser("list", help="List discovered extensions.")
    p_elist.add_argument("--course-dir", default="", help="Optional course directory for overrides.")
    p_elist.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_eval = ext_sub.add_parser("validate", help="Validate an extension directory.")
    p_eval.add_argument("path", help="Path to extension directory.")
    p_eval.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_evall = ext_sub.add_parser("validate-all", help="Validate all discovered extensions.")
    p_evall.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_een = ext_sub.add_parser("enable", help="Enable an extension by id.")
    p_een.add_argument("ext_id", help="Extension id.")
    p_een.add_argument("--course-dir", default="", help="Optional course directory override.")
    p_edis = ext_sub.add_parser("disable", help="Disable an extension by id.")
    p_edis.add_argument("ext_id", help="Extension id.")
    p_edis.add_argument("--course-dir", default="", help="Optional course directory override.")
    p_erun = ext_sub.add_parser("run", help="Run a CLI command declared by an enabled extension.")
    p_erun.add_argument("ext_id", help="Extension id.")
    p_erun.add_argument("cmd_name", help="Declared CLI command name.")
    p_erun.add_argument("args", nargs=argparse.REMAINDER, help="Arguments forwarded after --.")

    return parser


def main(argv: list[str] | None = None) -> int:
    ui_style.configure_windows_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    handlers = {
        "init": cmd_init,
        "ingest": cmd_ingest,
        "screen-toc": cmd_screen_toc,
        "sync-plan": cmd_sync_plan,
        "mark-synced": cmd_mark_synced,
        "notion-plan": cmd_notion_plan,
        "drive-upload": cmd_drive_upload,
        "report": cmd_report,
        "bundle-nlm": cmd_bundle_nlm,
        "export-deadlines": cmd_export_deadlines,
        "record-nlm-usage": cmd_record_nlm_usage,
        "profile-init": cmd_profile_init,
        "profile-show": cmd_profile_show,
        "status": cmd_status,
        "strictness": cmd_strictness,
        "sources": cmd_sources,
        "instructions": cmd_instructions,
        "studio": cmd_studio,
        "retrieve-plan": cmd_retrieve_plan,
        "deep-research": cmd_deep_research,
        "config": cmd_config,
        "anki": cmd_anki,
        "sync": cmd_sync,
        "setup-check": cmd_setup_check,
        "style": cmd_style,
        "extensions": cmd_extensions,
    }
    handler = handlers.get(args.command)
    return handler(args) if handler else 1


if __name__ == "__main__":
    raise SystemExit(main())
