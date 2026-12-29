#!/usr/bin/env python3
"""Pure stdlib HTML-to-Markdown conversion and document title sniffing for course_sync."""

from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile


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
