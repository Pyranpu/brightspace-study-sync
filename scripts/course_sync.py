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
import doctor  # noqa: E402
import extension_registry  # noqa: E402
import ui_style  # noqa: E402

from course_sync_io import (  # noqa: E402,F401
    CATEGORY_DIRS,
    CATEGORY_PREFIX,
    EXCLUDED_TYPE_IDENTIFIERS,
    GEMINI_DRIVE_MAX_BYTES,
    LOCK_MODES,
    NOTEBOOKLM_ALLOWED_EXTENSIONS,
    NOTEBOOKLM_FORBIDDEN_PATHS,
    NOTION_THEMES,
    RECOMMENDED_MAX_NLM_SOURCES,
    STUDY_STYLES,
    VALID_STORAGE_MODES,
    VALID_WORKFLOW_MODES,
    VIDEO_EXTENSIONS,
    WINDOWS_RESERVED_NAMES,
    WORKSPACE_EXTRA_DIRS,
    compute_sha256_bytes,
    compute_sha256_file,
    get_profile_path,
    is_primary_local_path,
    load_course_state,
    load_user_profile,
    resolve_source_group,
    sanitize_windows_filename,
    sanitize_windows_segment,
    save_json_atomic,
    save_user_profile,
    slugify,
    utc_now_iso,
    validate_downloaded_file,
)
from course_sync_html import (  # noqa: E402,F401
    HTMLToMarkdownParser,
    _BULLET_START_RE,
    _COVER_BOILERPLATE_RE,
    _DANGLING_CONNECTOR_RE,
    _GENERIC_PDF_META_RE,
    _SMALL_TITLE_WORDS,
    _extract_docx_title,
    _extract_heading_from_page_lines,
    _extract_html_from_zip,
    _extract_pdf_page_heading,
    _extract_pdf_title,
    _extract_pptx_title,
    _is_boilerplate_heading_line,
    _smart_title_case,
    extract_pdf_outline,
    html_to_markdown,
    sniff_document_title,
)
from course_sync_reports import (  # noqa: E402,F401
    _build_sync_report,
    _ics_utc_stamp,
    _yaml_quote,
    export_deadlines,
    generate_course_index_and_summaries,
)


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
    agents_src = plugin_root / "agents"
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
            sig = "|".join(
                [
                    str(item.get("title") or ""),
                    str(item.get("due_date") or ""),
                    str(item.get("module_path") or ""),
                    str(item.get("status") or ""),
                ]
            )
            item["notion_synced_sha256"] = str(item.get("sha256") or "").strip() or compute_sha256_bytes(sig.encode("utf-8"))[:16]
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

    p_doc = sub.add_parser("doctor", help="Check Python runtime, MCP/hooks config, and Study Panel port readiness.")
    p_doc.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="Emit structured JSON.")
    p_doc.add_argument("--host", default="127.0.0.1", help="Study Panel host to check (default: 127.0.0.1).")
    p_doc.add_argument("--port", type=int, default=9495, help="Study Panel port to check (default: 9495).")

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
        "config": cmd_config,
        "anki": cmd_anki,
        "sync": cmd_sync,
        "setup-check": cmd_setup_check,
        "style": cmd_style,
        "doctor": doctor.cmd_doctor,
        "extensions": cmd_extensions,
    }
    handler = handlers.get(args.command)
    return handler(args) if handler else 1


if __name__ == "__main__":
    raise SystemExit(main())
