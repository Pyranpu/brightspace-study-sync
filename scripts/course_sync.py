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
import sys
import tempfile
from typing import Any
from urllib.parse import unquote, urlparse
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timezone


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

NOTEBOOKLM_ALLOWED_EXTENSIONS = {
    ".pdf",
    ".md",
    ".txt",
    ".docx",
    ".pptx",
    ".mp3",
    ".m4a",
    ".jpg",
    ".png",
}

NOTEBOOKLM_FORBIDDEN_PATHS = (
    "manifest.json",
    "sync_report.md",
    "course_config.json",
    "AGENTS.md",
    "CLAUDE.md",
    "notebooklm_custom_instructions.txt",
)

LOCK_MODES = {"strict_notebooklm", "local_and_notebooklm", "local_only"}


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
        os.replace(tmp_path, target)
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


def sanitize_windows_segment(name: str, fallback: str = "item") -> str:
    """Sanitize a filename stem or path segment for Windows and POSIX."""
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", name)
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
    stem = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "-", p.stem)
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


def _extract_pdf_title(path: Path) -> str:
    """Scan PDF metadata header for /Title (...)."""
    raw = path.read_bytes()[:262144]
    match = re.search(rb"/Title\s*\(([^()\\]{1,200}(?:\\.[^()\\]{0,200})*)\)", raw)
    if not match:
        return ""
    val = match.group(1)
    if val.startswith(b"\xfe\xff"):
        return val[2:].decode("utf-16-be", errors="ignore").strip()
    decoded = val.decode("latin-1", errors="ignore")
    decoded = decoded.replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\")
    return decoded.strip()


def sniff_document_title(path: Path) -> str:
    """Extract an embedded document title from .docx, .pptx, or .pdf safely."""
    ext = path.suffix.lower()
    try:
        if ext == ".docx":
            return _extract_docx_title(path)
        if ext == ".pptx":
            return _extract_pptx_title(path)
        if ext == ".pdf":
            return _extract_pdf_title(path)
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
            r"\boffice[\s_-]*hours\b",
            r"\bgrading\b",
            r"\bschedule\b",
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
            r"\bchapter\b",
        ),
    ),
    (
        "01-Lectures",
        (
            r"\bweek[\s_-]*\d+\b",
            r"\bmodule[\s_-]*\d+\b",
            r"\bunit[\s_-]*\d+\b",
            r"\bsession[\s_-]*\d+\b",
            r"\bclass[\s_-]*\d+\b",
        ),
    ),
]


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
    combined = re.sub(r"[_-]+", " ", combined)
    for category, patterns in CLASSIFICATION_RULES:
        for pat in patterns:
            if re.search(pat, combined):
                return category
    return "99-Unsorted"


def _extract_sequence_number(
    category: str,
    topic_title: str,
    extracted_doc_title: str,
    original_filename: str,
    module_title: str,
) -> int | None:
    """Extract a category-relevant number (e.g. Lecture 3 -> 3, Tutorial 5 -> 5)."""
    text = " | ".join(
        p for p in (topic_title, extracted_doc_title, Path(original_filename).stem, module_title) if p
    )
    prefix = CATEGORY_PREFIX.get(category, "U")
    specific_patterns: dict[str, list[str]] = {
        "L": [r"\b(?:lecture|lec|l|week|module|session)\s*0*(\d{1,3})\b"],
        "T": [r"\b(?:tutorial|tut|lab|t|workshop)\s*0*(\d{1,3})\b"],
        "A": [r"\b(?:assignment|homework|hw|pset|project|a)\s*0*(\d{1,3})\b"],
        "R": [r"\b(?:reading|chapter|ch|r)\s*0*(\d{1,3})\b"],
        "REV": [r"\b(?:review|midterm|rev)\s*0*(\d{1,3})\b"],
        "INFO": [r"\b(?:info)\s*0*(\d{1,3})\b"],
    }
    for pat in specific_patterns.get(prefix, []):
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            return int(m.group(1))
    m_num = re.search(r"\b0*(\d{1,2})\b", topic_title)
    if m_num:
        return int(m_num.group(1))
    return None


def build_clean_filename(
    category: str,
    topic_title: str,
    extracted_doc_title: str,
    original_filename: str,
    module_title: str,
) -> str:
    """Build a deterministic prefixed Windows-safe filename like L03_Topic-Name.pdf."""
    prefix = CATEGORY_PREFIX.get(category, "U")
    ext = Path(original_filename).suffix.lower() or ""
    ext = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "", ext)
    num = _extract_sequence_number(
        category, topic_title, extracted_doc_title, original_filename, module_title
    )

    base_title = topic_title.strip() or extracted_doc_title.strip() or Path(original_filename).stem
    # Strip redundant leading category label + number so L03_Lecture-3-Intro becomes L03_Intro
    cleaned_title = re.sub(
        r"^(?:lecture|lec|tutorial|tut|lab|assignment|homework|hw|reading|review|week|module|l|t|a|r|rev)"
        r"(?:\s*0*\d{1,3})?\s*[:\-_.\s]*",
        "",
        base_title,
        flags=re.IGNORECASE,
    ).strip()
    if not cleaned_title:
        cleaned_title = base_title

    stem_slug = sanitize_windows_segment(cleaned_title, fallback="material")
    if num is not None:
        tag = f"{prefix}{num:02d}"
    else:
        tag = prefix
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


def _is_excluded_assessment(
    type_identifier: str, url: str, activity_type: Any = None
) -> bool:
    """Return True if a topic represents a quiz, exam, or survey."""
    if type_identifier.strip().lower() in EXCLUDED_TYPE_IDENTIFIERS:
        return True
    if activity_type == 4:
        return True
    low_url = url.lower()
    if "/d2l/lms/quizzing/" in low_url or "/d2l/lms/survey/" in low_url:
        return True
    if re.search(r"[?&]type=(?:quiz|survey|exam)\b", low_url):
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
    """Normalize spaces and underscores for browser download matching."""
    return re.sub(r"[\s_]+", "_", name.strip().lower()).strip("_")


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
) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "course_code": course_code,
        "course_title": title or course_code,
        "brightspace_url": url,
        "org_unit_id": org_unit_id,
        "source_lock_mode": "local_only",
        "sync": {
            "google_drive": {
                "enabled": False,
                "folder_id": None,
                "folder_name": course_code,
            },
            "notebooklm": {
                "enabled": False,
                "notebook_id": None,
                "notebook_url": "",
                "sources_dirty_chat_reset_needed": False,
            },
        },
    }


def _default_manifest(course_code: str) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "course_code": course_code,
        "updated_at": utc_now_iso(),
        "items": {},
    }


def _render_course_agents_md(course_code: str, title: str) -> str:
    return (
        f"# {course_code} Study Workspace Instructions\n\n"
        f"Course: {title or course_code}\n\n"
        "## Guardrails\n"
        "- Graded quizzes, exams, and active timed assessments are excluded and must never be scraped.\n"
        "- Only primary course files in `sources/` and `pages/` belong in NotebookLM Sources.\n"
        "- Keep `notes/`, `style-guides/`, `manifest.json`, `course_config.json`, `sync_report.md`, "
        "`AGENTS.md`, and `CLAUDE.md` out of NotebookLM Sources; pass rules via `notebooklm_custom_instructions.txt`.\n"
        "- When `source_lock_mode` is `strict_notebooklm` in `course_config.json`, answer course questions "
        "by querying the locked NotebookLM notebook instead of relying on ungrounded model memory.\n"
    )


def _render_gitignore() -> str:
    return (
        "sources/\n"
        "pages/\n"
        ".sync_staging/\n"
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


def cmd_init(args: argparse.Namespace) -> int:
    """Scaffold an isolated per-course study workspace."""
    course_code = sanitize_windows_segment(args.course.strip(), fallback="COURSE")
    root = Path(args.root).expanduser() if args.root else (Path.home() / "Documents" / "Brightspace-Courses")
    course_dir = root / course_code
    course_dir.mkdir(parents=True, exist_ok=True)

    for cat_dir, _ in CATEGORY_DIRS:
        (course_dir / "sources" / cat_dir).mkdir(parents=True, exist_ok=True)
    for extra in WORKSPACE_EXTRA_DIRS:
        (course_dir / extra).mkdir(parents=True, exist_ok=True)

    config_path = course_dir / "course_config.json"
    if not config_path.exists():
        save_json_atomic(
            config_path,
            _default_config(course_code, args.title or "", args.url or "", args.org_unit_id or ""),
        )

    manifest_path = course_dir / "manifest.json"
    if not manifest_path.exists():
        save_json_atomic(manifest_path, _default_manifest(course_code))

    agents_text = _render_course_agents_md(course_code, args.title or "")
    for md_name in ("AGENTS.md", "CLAUDE.md"):
        md_path = course_dir / md_name
        if not md_path.exists():
            md_path.write_text(agents_text, encoding="utf-8")

    gitignore_path = course_dir / ".gitignore"
    if not gitignore_path.exists():
        gitignore_path.write_text(_render_gitignore(), encoding="utf-8")

    print(f"Initialized course workspace: {course_dir}")
    return 0


def _build_sync_report(course_code: str, manifest: dict[str, Any]) -> str:
    """Generate markdown audit ledger from manifest items."""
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


def cmd_ingest(args: argparse.Namespace) -> int:
    """Ingest Brightspace TOC JSON plus downloaded/HTML files into the workspace."""
    course_dir = Path(args.course_dir)
    config, manifest = load_course_state(course_dir)
    toc_path = Path(args.toc)
    with toc_path.open("r", encoding="utf-8") as fh:
        toc_data = json.load(fh)

    downloads_dir = Path(args.downloads_dir) if args.downloads_dir else None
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

    for topic in topics:
        tid = topic["topic_id"]
        prev = existing_items.get(tid, {})
        prev_locked = bool(prev.get("locked", False))
        t_type = topic["type_identifier"]
        t_url = topic["url"]
        mod_path = topic["module_path"]
        mod_title = mod_path.split(" / ")[-1]

        # 1. Hard assessment exclusion
        if _is_excluded_assessment(t_type, t_url, topic.get("activity_type")):
            item = {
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
                "synced_at": now,
                "locked": prev_locked,
                "active_for_query": False,
                "is_primary_source": False,
                "drive_file_id": None,
                "drive_synced_sha256": None,
                "notebooklm_synced_sha256": None,
                "notes": "Excluded graded or timed assessment.",
            }
            new_items[tid] = item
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
            full_md = frontmatter + md_body
            md_bytes = full_md.encode("utf-8")
            sha = compute_sha256_bytes(md_bytes)

            if prev_locked and prev.get("local_path"):
                rel_path = prev["local_path"]
                dest_path = course_dir / rel_path
                cat = prev.get("category", "pages")
            elif prev.get("sha256") == sha and prev.get("local_path") and (course_dir / prev["local_path"]).exists():
                rel_path = prev["local_path"]
                dest_path = course_dir / rel_path
                cat = prev.get("category", "pages")
            else:
                mod_slug = slugify(mod_title, fallback="module")
                base_md = "index.md" if t_type == "ModuleDescription" else f"{slugify(topic['title'], fallback=f'topic-{tid}')}.md"
                pages_sub = course_dir / "pages" / mod_slug
                own_prev = (course_dir / prev["local_path"]) if prev.get("local_path") else None
                dest_path = _resolve_collision(
                    pages_sub, base_md, reserved_paths, tid, own_prev
                )
                rel_path = dest_path.relative_to(course_dir).as_posix()
                cat = "pages"

            reserved_paths[dest_path] = tid
            if not args.dry_run and (prev.get("sha256") != sha or not dest_path.exists()):
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                dest_path.write_bytes(md_bytes)

            if prev.get("sha256") != sha:
                primary_changed = True

            new_items[tid] = {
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
                "synced_at": now,
                "locked": prev_locked,
                "active_for_query": prev.get("active_for_query", True),
                "is_primary_source": True,
                "drive_file_id": prev.get("drive_file_id"),
                "drive_synced_sha256": prev.get("drive_synced_sha256"),
                "notebooklm_synced_sha256": prev.get("notebooklm_synced_sha256"),
                "notes": "",
            }
            actions_preview.append((tid, "extracted_html", orig_html_name, rel_path))
            continue

        # 3. Match downloaded binary/document file in --downloads-dir
        matched_dl = _match_topic_file(topic, download_candidates, used_downloads)
        if matched_dl is not None:
            used_downloads.add(matched_dl)
            sha = compute_sha256_file(matched_dl)
            doc_title = sniff_document_title(matched_dl)

            if prev_locked and prev.get("local_path"):
                cat = prev.get("category") or classify_material(
                    mod_path, topic["title"], doc_title, matched_dl.name
                )
                rel_path = prev["local_path"]
                dest_path = course_dir / rel_path
            elif prev.get("sha256") == sha and prev.get("local_path") and (course_dir / prev["local_path"]).exists():
                cat = prev.get("category") or classify_material(
                    mod_path, topic["title"], doc_title, matched_dl.name
                )
                rel_path = prev["local_path"]
                dest_path = course_dir / rel_path
            else:
                cat = classify_material(mod_path, topic["title"], doc_title, matched_dl.name)
                clean_name = build_clean_filename(
                    cat, topic["title"], doc_title, matched_dl.name, mod_title
                )
                dest_dir = course_dir / "sources" / cat
                own_prev = (course_dir / prev["local_path"]) if prev.get("local_path") else None
                dest_path = _resolve_collision(
                    dest_dir, clean_name, reserved_paths, tid, own_prev
                )
                rel_path = dest_path.relative_to(course_dir).as_posix()

            reserved_paths[dest_path] = tid
            if not args.dry_run and (prev.get("sha256") != sha or not dest_path.exists()):
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(matched_dl, dest_path)

            if prev.get("sha256") != sha:
                primary_changed = True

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
                "synced_at": now,
                "locked": prev_locked,
                "active_for_query": prev.get("active_for_query", True),
                "is_primary_source": True,
                "drive_file_id": prev.get("drive_file_id"),
                "drive_synced_sha256": prev.get("drive_synced_sha256"),
                "notebooklm_synced_sha256": prev.get("notebooklm_synced_sha256"),
                "notes": f"Embedded title: {doc_title}" if doc_title else "",
            }
            actions_preview.append((tid, "downloaded", matched_dl.name, rel_path))
            continue

        # 4. External link stub
        if _is_external_url(t_url, t_type):
            stub_content = (
                f"---\n"
                f"title: {_yaml_quote(topic['title'])}\n"
                f"module: {_yaml_quote(mod_path)}\n"
                f"topic_id: {_yaml_quote(tid)}\n"
                f"source_url: {_yaml_quote(t_url)}\n"
                f"synced_at: {_yaml_quote(now)}\n"
                f"---\n\n"
                f"# {topic['title']}\n\n"
                f"External resource: [{t_url}]({t_url})\n"
            )
            stub_bytes = stub_content.encode("utf-8")
            sha = compute_sha256_bytes(stub_bytes)
            if prev_locked and prev.get("local_path"):
                rel_path = prev["local_path"]
                dest_path = course_dir / rel_path
            elif prev.get("sha256") == sha and prev.get("local_path") and (course_dir / prev["local_path"]).exists():
                rel_path = prev["local_path"]
                dest_path = course_dir / rel_path
            else:
                link_slug = slugify(topic["title"], fallback=f"link-{tid}")
                own_prev = (course_dir / prev["local_path"]) if prev.get("local_path") else None
                dest_path = _resolve_collision(
                    course_dir / "pages" / "links",
                    f"{link_slug}.md",
                    reserved_paths,
                    tid,
                    own_prev,
                )
                rel_path = dest_path.relative_to(course_dir).as_posix()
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
                "synced_at": now,
                "locked": prev_locked,
                "active_for_query": False,
                "is_primary_source": False,
                "drive_file_id": prev.get("drive_file_id"),
                "drive_synced_sha256": prev.get("drive_synced_sha256"),
                "notebooklm_synced_sha256": None,
                "notes": "External URL logged as Markdown stub.",
            }
            actions_preview.append((tid, "external_link_logged", "-", rel_path))
            continue

        # 5. Missing file / DRM / LTI tool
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
            "synced_at": now,
            "locked": prev_locked,
            "active_for_query": False,
            "is_primary_source": False,
            "drive_file_id": None,
            "drive_synced_sha256": None,
            "notebooklm_synced_sha256": None,
            "notes": note,
        }
        actions_preview.append((tid, "needs_manual_action", topic.get("filename", "") or "-", "-"))

    if args.dry_run:
        print("DRY RUN - proposed ingest actions:")
        print(f"{'TOPIC_ID':<14} {'STATUS':<22} {'ORIGINAL':<32} {'TARGET'}")
        for tid, st, orig, dest in actions_preview:
            print(f"{tid:<14} {st:<22} {orig[:30]:<32} {dest}")
        return 0

    manifest["updated_at"] = now
    manifest["items"] = new_items
    save_json_atomic(course_dir / "manifest.json", manifest)

    if primary_changed and config.get("sync", {}).get("notebooklm", {}).get("enabled"):
        config.setdefault("sync", {}).setdefault("notebooklm", {})["sources_dirty_chat_reset_needed"] = True
        save_json_atomic(course_dir / "course_config.json", config)

    report_md = _build_sync_report(config.get("course_code", course_dir.name), manifest)
    (course_dir / "sync_report.md").write_text(report_md, encoding="utf-8")
    print(f"Ingested {len(actions_preview)} topics into {course_dir}")
    return 0


def build_custom_instructions(course_dir: Path, max_chars: int = 10000) -> str:
    """Build NotebookLM Configure Chat > Custom instructions strictly capped at max_chars."""
    cdir = Path(course_dir)
    config, manifest = load_course_state(cdir)
    code = config.get("course_code", cdir.name)
    title = config.get("course_title", code)
    active_primary = [
        item
        for item in manifest.get("items", {}).values()
        if item.get("active_for_query") and item.get("is_primary_source")
    ]

    sections = [
        f"Course: {code} ({title})",
        "",
        "Grounding and Citation Rules:",
        "- Answer strictly from the primary course sources checked in NotebookLM Sources.",
        "- Cite exact source titles and page/slide numbers when supported by the sources.",
        "- Never invent citations, equations, or policies not present in enabled sources.",
        "- If a question requires graded quiz/exam materials or missing files, state the gap clearly.",
        f"- Active primary sources count: {len(active_primary)}",
    ]

    style_dir = cdir / "style-guides"
    if style_dir.exists():
        for md_file in sorted(style_dir.glob("*.md")):
            content = md_file.read_text(encoding="utf-8", errors="replace").strip()
            if content:
                sections.extend(["", f"## Style Guide: {md_file.name}", content])

    agents_file = cdir / "AGENTS.md"
    if agents_file.exists():
        content = agents_file.read_text(encoding="utf-8", errors="replace").strip()
        if content:
            sections.extend(["", "## Workspace Rules", content])

    text = "\n".join(sections).replace("\u2014", "-")
    if len(text) > max_chars:
        suffix = "\n[Truncated to fit limit]"
        text = text[: max(0, max_chars - len(suffix))].rstrip() + suffix
    return text[:max_chars]


def _is_valid_primary_source_path(local_path: str) -> bool:
    return local_path.startswith(("sources/", "pages/")) and not any(
        local_path == p or local_path.startswith("style-guides/")
        for p in NOTEBOOKLM_FORBIDDEN_PATHS
    )


def _is_notebooklm_eligible(item: dict[str, Any]) -> bool:
    if item.get("active_for_query") is not True:
        return False
    if item.get("is_primary_source") is not True:
        return False
    local_path = str(item.get("local_path") or "")
    if not _is_valid_primary_source_path(local_path):
        return False
    if Path(local_path).suffix.lower() not in NOTEBOOKLM_ALLOWED_EXTENSIONS:
        return False
    return True


def compute_lock_status(course_dir: Path) -> dict[str, Any]:
    """Compute NotebookLM source-lock verification status and policy violations."""
    cdir = Path(course_dir)
    config, manifest = load_course_state(cdir)
    items = list(manifest.get("items", {}).values())

    lock_mode = str(config.get("source_lock_mode", "local_only"))
    nlm_cfg = config.get("sync", {}).get("notebooklm", {})
    notebooklm_enabled = bool(nlm_cfg.get("enabled", False))
    notebook_url = str(nlm_cfg.get("notebook_url") or "").strip()
    dirty_reset = bool(nlm_cfg.get("sources_dirty_chat_reset_needed", False))

    active_items = [i for i in items if i.get("active_for_query") is True]
    primary_items = [i for i in items if i.get("is_primary_source") is True]
    active_count = len(active_items)
    total_primary_count = len(primary_items)

    pending_nlm_sync_count = sum(
        1
        for i in items
        if _is_notebooklm_eligible(i)
        and i.get("sha256")
        and i.get("notebooklm_synced_sha256") != i.get("sha256")
    )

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
        lp = str(item.get("local_path") or "")
        if item.get("is_primary_source") is not True:
            violations.append(f"Active item '{tid}' is not marked is_primary_source.")
        if not _is_valid_primary_source_path(lp):
            violations.append(f"Active item '{tid}' has non-primary local_path '{lp}'.")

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

    return {
        "is_securely_locked": is_securely_locked,
        "lock_mode": lock_mode,
        "notebooklm_enabled": notebooklm_enabled,
        "notebook_url": notebook_url,
        "sources_dirty_chat_reset_needed": dirty_reset,
        "active_count": active_count,
        "total_primary_count": total_primary_count,
        "pending_nlm_sync_count": pending_nlm_sync_count,
        "quota_pool_label": quota_pool_label,
        "status_label": status_label,
        "violations": violations,
    }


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

    if target == "google_drive":
        for item in items:
            lp = str(item.get("local_path") or "")
            sha = str(item.get("sha256") or "")
            if not lp.startswith(("sources/", "pages/")) or not sha:
                continue
            if item.get("drive_synced_sha256") != sha or not item.get("drive_file_id"):
                pending.append(item)
    elif target == "notebooklm":
        for item in items:
            sha = str(item.get("sha256") or "")
            if not sha:
                continue
            if _is_notebooklm_eligible(item) and item.get("notebooklm_synced_sha256") != sha:
                pending.append(item)
        instructions = build_custom_instructions(course_dir, max_chars=10000)
        (course_dir / "notebooklm_custom_instructions.txt").write_text(
            instructions, encoding="utf-8"
        )

    payload = {
        "target": target,
        "course_code": config.get("course_code", course_dir.name),
        "count": len(pending),
        "items": pending,
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


def cmd_mark_synced(args: argparse.Namespace) -> int:
    """Record remote sync completion for a topic in manifest.json."""
    course_dir = Path(args.course_dir)
    _, manifest = load_course_state(course_dir)
    items = manifest.get("items", {})
    tid = str(args.topic_id)
    if tid not in items:
        print(f"Topic ID not found in manifest: {tid}", file=sys.stderr)
        return 1

    item = items[tid]
    sha = item.get("sha256") or ""
    if args.target == "google_drive":
        item["drive_synced_sha256"] = sha
        if args.remote_id:
            item["drive_file_id"] = args.remote_id
    elif args.target == "notebooklm":
        item["notebooklm_synced_sha256"] = sha

    manifest["updated_at"] = utc_now_iso()
    save_json_atomic(course_dir / "manifest.json", manifest)
    print(f"Marked {tid} synced for {args.target}.")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    """Regenerate and print sync_report.md."""
    course_dir = Path(args.course_dir)
    config, manifest = load_course_state(course_dir)
    report_md = _build_sync_report(config.get("course_code", course_dir.name), manifest)
    (course_dir / "sync_report.md").write_text(report_md, encoding="utf-8")
    print(report_md)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Manage isolated Brightspace study workspaces and sync plans."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Initialize a course workspace directory.")
    p_init.add_argument("--course", required=True, help="Course code (e.g. ENG201).")
    p_init.add_argument("--title", default="", help="Course title.")
    p_init.add_argument("--url", default="", help="Brightspace course URL.")
    p_init.add_argument("--org-unit-id", default="", help="Brightspace org unit ID.")
    p_init.add_argument("--root", default="", help="Courses root directory.")

    p_ingest = sub.add_parser("ingest", help="Ingest TOC JSON and downloaded/HTML files.")
    p_ingest.add_argument("--course-dir", required=True, help="Path to course workspace.")
    p_ingest.add_argument("--toc", required=True, help="Path to TOC JSON file.")
    p_ingest.add_argument("--downloads-dir", default="", help="Directory of downloaded files.")
    p_ingest.add_argument("--html-dir", default="", help="Directory of saved HTML pages.")
    p_ingest.add_argument("--dry-run", action="store_true", help="Preview actions without writing.")

    p_plan = sub.add_parser("sync-plan", help="Generate pending sync plan JSON.")
    p_plan.add_argument("--course-dir", required=True, help="Path to course workspace.")
    p_plan.add_argument(
        "--target", required=True, choices=["google_drive", "notebooklm"], help="Sync target."
    )

    p_mark = sub.add_parser("mark-synced", help="Mark a topic synced for a target.")
    p_mark.add_argument("--course-dir", required=True, help="Path to course workspace.")
    p_mark.add_argument(
        "--target", required=True, choices=["google_drive", "notebooklm"], help="Sync target."
    )
    p_mark.add_argument("--topic-id", required=True, help="Manifest topic_id.")
    p_mark.add_argument("--remote-id", default="", help="Remote file ID (Google Drive).")

    p_report = sub.add_parser("report", help="Regenerate and print sync_report.md.")
    p_report.add_argument("--course-dir", required=True, help="Path to course workspace.")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "init":
        return cmd_init(args)
    if args.command == "ingest":
        return cmd_ingest(args)
    if args.command == "sync-plan":
        return cmd_sync_plan(args)
    if args.command == "mark-synced":
        return cmd_mark_synced(args)
    if args.command == "report":
        return cmd_report(args)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
