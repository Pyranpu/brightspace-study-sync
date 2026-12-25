#!/usr/bin/env python3
"""Study Guide, OMML Math/Table Compiler, Pass 2 Patcher, and BSS-030 Cheat Sheet Generator."""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any
import xml.etree.ElementTree as ET


def _find_repo_root(start: Path | None = None) -> Path:
    here = (start or Path(__file__).resolve()).parent
    for candidate in (here, *here.parents):
        if (candidate / "plugin.json").is_file():
            return candidate
    return here.parent


SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = _find_repo_root(Path(__file__).resolve())
_CORE_SCRIPTS_DIR = REPO_ROOT / "scripts"
for _p in (SCRIPTS_DIR, _CORE_SCRIPTS_DIR):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

OMML_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
WORD_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

AF3_CONFIDENCE_THRESHOLD = 0.80
VALID_LAYOUT_MODES = ("standard", "anki_paper")
VALID_CHEAT_SHEET_MODES = ("digital", "print_default", "print_standalone")

_GREEK_AND_SYMBOLS: dict[str, str] = {
    "alpha": "\u03b1",
    "beta": "\u03b2",
    "gamma": "\u03b3",
    "delta": "\u03b4",
    "epsilon": "\u03b5",
    "varepsilon": "\u03b5",
    "zeta": "\u03b6",
    "eta": "\u03b7",
    "theta": "\u03b8",
    "vartheta": "\u03d1",
    "iota": "\u03b9",
    "kappa": "\u03ba",
    "lambda": "\u03bb",
    "mu": "\u03bc",
    "nu": "\u03bd",
    "xi": "\u03be",
    "pi": "\u03c0",
    "rho": "\u03c1",
    "sigma": "\u03c3",
    "tau": "\u03c4",
    "upsilon": "\u03c5",
    "phi": "\u03c6",
    "varphi": "\u03c6",
    "chi": "\u03c7",
    "psi": "\u03c8",
    "omega": "\u03c9",
    "Gamma": "\u0393",
    "Delta": "\u0394",
    "Theta": "\u0398",
    "Lambda": "\u039b",
    "Xi": "\u039e",
    "Pi": "\u03a0",
    "Sigma": "\u03a3",
    "Phi": "\u03a6",
    "Psi": "\u03a8",
    "Omega": "\u03a9",
    "pm": "\u00b1",
    "mp": "\u2213",
    "times": "\u00d7",
    "div": "\u00f7",
    "cdot": "\u22c5",
    "leq": "\u2264",
    "le": "\u2264",
    "geq": "\u2265",
    "ge": "\u2265",
    "neq": "\u2260",
    "ne": "\u2260",
    "approx": "\u2248",
    "equiv": "\u2261",
    "infty": "\u221e",
    "partial": "\u2202",
    "nabla": "\u2207",
    "sum": "\u2211",
    "prod": "\u220f",
    "int": "\u222b",
    "rightarrow": "\u2192",
    "to": "\u2192",
    "leftarrow": "\u2190",
    "Rightarrow": "\u21d2",
    "degree": "\u00b0",
    "circ": "\u00b0",
}

_SLOT_CHECK_SLIDE_RE = re.compile(r"\[CHECK\s+SLIDE(?:\s+(?:#|\d+))?\]", re.IGNORECASE)
_SLOT_UNVERIFIED_RE = re.compile(r"\[UNVERIFIED\]", re.IGNORECASE)
_SLOT_IMAGE_RE = re.compile(r"\bSOURCE_IMAGE_(\d+)\b")

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_BULLET_RE = re.compile(r"^\s*(?:[-*]|\d+\.)\s+(.+?)\s*$")
_IMAGE_MD_RE = re.compile(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$")
_PIPE_ROW_RE = re.compile(r"^\s*\|(.+)\|\s*$")
_PIPE_SEP_RE = re.compile(r"^\s*\|?(?:\s*:?-{2,}:?\s*\|)+\s*:?-{2,}:?\s*\|?\s*$")

# Exam-Compliance Linter patterns
_WORKED_EXAMPLE_RE = re.compile(
    r"(?:"
    r"\b(?:worked\s+example|example\s*\d*|solution|given\s*:|find\s*:|step\s*\d+\s*:)\b"
    r"|=\s*-?\d+(?:\.\d+)?\s*[*/+-]\s*-?\d+(?:\.\d+)?\s*=\s*-?\d+(?:\.\d+)?"
    r"|\be\.g\.\s*,\s*[A-Za-z_]+\s*=\s*-?\d+(?:\.\d+)?"
    r")",
    re.IGNORECASE,
)
_PAST_EXAM_TAG_RE = re.compile(
    r"\b(?:MT\s*\d+\s*Q\s*\d+|Midterm\s*\d*\s*Q\s*\d+|Final\s*(?:Exam\s*)?Q\s*\d+|Quiz\s*\d+\s*Q\s*\d+|Exam\s*\d{4}\s*Q\s*\d+)\b",
    re.IGNORECASE,
)
_DIAGRAM_NUMERIC_RE = re.compile(
    r"(?:"
    r"\[(?:diagram|fig(?:ure)?|sketch)[^\]]*\b\d+(?:\.\d+)?\s*(?:kN|N|MPa|kPa|Pa|mm|cm|m|km|kg|g|s|ms|Hz|kHz|V|mV|A|mA|ohm|deg|rad)\b[^\]]*\]"
    r"|\b\d+(?:\.\d+)?\s*(?:kN/m\^?2?|kN/m|kN|MPa|kPa|mm|cm|m/s|kg/m\^?3)\b"
    r")",
    re.IGNORECASE,
)
_FS_PAGE_TAG_RE = re.compile(r"\(FS\s+Pg\.\s*\d+\)")


def _make_omml_el(tag: str, text: str | None = None) -> ET.Element:
    el = ET.Element(f"{{{OMML_NS}}}{tag}")
    if text is not None:
        el.text = text
    return el


def _make_omml_run(text: str) -> ET.Element:
    r = _make_omml_el("r")
    t = _make_omml_el("t", text)
    r.append(t)
    return r


def _skip_ws(expr: str, idx: int) -> int:
    while idx < len(expr) and expr[idx].isspace():
        idx += 1
    return idx


def _read_group(expr: str, idx: int) -> tuple[str, int]:
    """Read a braced group {...} or single token/atom starting at idx."""
    idx = _skip_ws(expr, idx)
    if idx >= len(expr):
        return "", idx
    if expr[idx] == "{":
        depth = 0
        start = idx + 1
        i = idx
        while i < len(expr):
            ch = expr[i]
            if ch == "\\" and i + 1 < len(expr):
                i += 2
                continue
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return expr[start:i], i + 1
            i += 1
        return expr[start:], len(expr)
    if expr[idx] == "\\":
        i = idx + 1
        while i < len(expr) and expr[i].isalpha():
            i += 1
        if i == idx + 1 and i < len(expr):
            i += 1
        return expr[idx:i], i
    return expr[idx], idx + 1


def _parse_latex_nodes(expr: str) -> list[ET.Element]:
    """Convert a LaTeX math expression into a list of OMML child elements."""
    nodes: list[ET.Element] = []
    i = 0
    n = len(expr)

    while i < n:
        ch = expr[i]
        if ch.isspace():
            i += 1
            continue

        if ch == "{":
            group_str, i = _read_group(expr, i)
            base_nodes = _parse_latex_nodes(group_str)
            node = _wrap_base(base_nodes)
        elif ch == "\\":
            j = i + 1
            while j < n and expr[j].isalpha():
                j += 1
            cmd = expr[i + 1 : j]
            if not cmd and j < n:
                sym = expr[j]
                i = j + 1
                node = _make_omml_run(sym)
            else:
                i = j
                if cmd == "frac":
                    num_str, i = _read_group(expr, i)
                    den_str, i = _read_group(expr, i)
                    f_el = _make_omml_el("f")
                    num_el = _make_omml_el("num")
                    for c in _parse_latex_nodes(num_str) or [_make_omml_run("")]:
                        num_el.append(c)
                    den_el = _make_omml_el("den")
                    for c in _parse_latex_nodes(den_str) or [_make_omml_run("")]:
                        den_el.append(c)
                    f_el.append(num_el)
                    f_el.append(den_el)
                    node = f_el
                elif cmd == "sqrt":
                    deg_str = ""
                    i = _skip_ws(expr, i)
                    if i < n and expr[i] == "[":
                        end_br = expr.find("]", i + 1)
                        if end_br != -1:
                            deg_str = expr[i + 1 : end_br]
                            i = end_br + 1
                    rad_str, i = _read_group(expr, i)
                    rad_el = _make_omml_el("rad")
                    deg_el = _make_omml_el("deg")
                    if deg_str:
                        for c in _parse_latex_nodes(deg_str):
                            deg_el.append(c)
                    e_el = _make_omml_el("e")
                    for c in _parse_latex_nodes(rad_str) or [_make_omml_run("")]:
                        e_el.append(c)
                    rad_el.append(deg_el)
                    rad_el.append(e_el)
                    node = rad_el
                elif cmd in ("text", "mathrm", "mathbf", "mathit"):
                    txt_str, i = _read_group(expr, i)
                    node = _make_omml_run(txt_str)
                elif cmd in ("left", "right"):
                    i = _skip_ws(expr, i)
                    if i < n:
                        delim = expr[i]
                        i += 1
                        if delim == "\\":
                            k = i
                            while k < n and expr[k].isalpha():
                                k += 1
                            delim_cmd = expr[i:k]
                            i = k
                            delim = {"{": "{", "}": "}", "langle": "\u27e8", "rangle": "\u27e9"}.get(delim_cmd, delim_cmd)
                        node = _make_omml_run("" if delim == "." else delim)
                    else:
                        continue
                elif cmd in _GREEK_AND_SYMBOLS:
                    node = _make_omml_run(_GREEK_AND_SYMBOLS[cmd])
                else:
                    node = _make_omml_run(cmd)
        elif ch in ("_", "^"):
            # Orphan script without preceding base; attach empty base
            node = _wrap_base([_make_omml_run("")])
        else:
            # Consume contiguous alphanumeric/operator run up to script or special char
            start = i
            i += 1
            node = _make_omml_run(expr[start:i])

        # Check for trailing _ and ^ scripts
        sub_str: str | None = None
        sup_str: str | None = None
        while True:
            k = _skip_ws(expr, i)
            if k < n and expr[k] == "_" and sub_str is None:
                sub_str, i = _read_group(expr, k + 1)
            elif k < n and expr[k] == "^" and sup_str is None:
                sup_str, i = _read_group(expr, k + 1)
            else:
                break

        if sub_str is not None and sup_str is not None:
            ss = _make_omml_el("sSubSup")
            e_el = _make_omml_el("e")
            e_el.append(node)
            sub_el = _make_omml_el("sub")
            for c in _parse_latex_nodes(sub_str) or [_make_omml_run("")]:
                sub_el.append(c)
            sup_el = _make_omml_el("sup")
            for c in _parse_latex_nodes(sup_str) or [_make_omml_run("")]:
                sup_el.append(c)
            ss.extend([e_el, sub_el, sup_el])
            nodes.append(ss)
        elif sub_str is not None:
            ss = _make_omml_el("sSub")
            e_el = _make_omml_el("e")
            e_el.append(node)
            sub_el = _make_omml_el("sub")
            for c in _parse_latex_nodes(sub_str) or [_make_omml_run("")]:
                sub_el.append(c)
            ss.extend([e_el, sub_el])
            nodes.append(ss)
        elif sup_str is not None:
            ss = _make_omml_el("sSup")
            e_el = _make_omml_el("e")
            e_el.append(node)
            sup_el = _make_omml_el("sup")
            for c in _parse_latex_nodes(sup_str) or [_make_omml_run("")]:
                sup_el.append(c)
            ss.extend([e_el, sup_el])
            nodes.append(ss)
        else:
            nodes.append(node)

    return nodes


def _wrap_base(children: list[ET.Element]) -> ET.Element:
    if len(children) == 1:
        return children[0]
    box = _make_omml_el("box")
    e_el = _make_omml_el("e")
    for c in children:
        e_el.append(c)
    box.append(e_el)
    return box


def sanitize_latex(expr: str) -> tuple[str, bool]:
    """Repair common LaTeX delimiter/brace imbalances so OMML conversion stays valid."""
    cleaned = expr.strip()
    repaired = False
    if cleaned.startswith("$$") and cleaned.endswith("$$") and len(cleaned) >= 4:
        cleaned = cleaned[2:-2].strip()
    elif cleaned.startswith("$") and cleaned.endswith("$") and len(cleaned) >= 2:
        cleaned = cleaned[1:-1].strip()
    elif cleaned.startswith("$") or cleaned.endswith("$"):
        cleaned = cleaned.strip("$").strip()
        repaired = True

    open_braces = 0
    i = 0
    while i < len(cleaned):
        if cleaned[i] == "\\" and i + 1 < len(cleaned):
            i += 2
            continue
        if cleaned[i] == "{":
            open_braces += 1
        elif cleaned[i] == "}":
            if open_braces > 0:
                open_braces -= 1
            else:
                cleaned = cleaned[:i] + cleaned[i + 1 :]
                repaired = True
                continue
        i += 1
    if open_braces > 0:
        cleaned += "}" * open_braces
        repaired = True

    return cleaned, repaired


def latex_to_omml(latex: str, display: bool = False) -> str:
    """Convert a LaTeX math expression into a well-formed Word OMML XML string."""
    ET.register_namespace("m", OMML_NS)
    ET.register_namespace("w", WORD_NS)
    cleaned, _ = sanitize_latex(latex)
    omath = ET.Element(f"{{{OMML_NS}}}oMath")
    omath.set(f"xmlns:w", WORD_NS)
    children = _parse_latex_nodes(cleaned)
    if not children:
        omath.append(_make_omml_run(""))
    else:
        for child in children:
            omath.append(child)

    if display:
        para = ET.Element(f"{{{OMML_NS}}}oMathPara")
        para.set("xmlns:w", WORD_NS)
        para.append(omath)
        return ET.tostring(para, encoding="unicode")
    return ET.tostring(omath, encoding="unicode")


def parse_csv_table(csv_text: str) -> dict[str, Any]:
    """Parse CSV text into a structured table dict."""
    reader = csv.reader(io.StringIO(csv_text.strip()))
    rows = [ [cell.strip() for cell in row] for row in reader if any(c.strip() for c in row) ]
    if not rows:
        return {"type": "table", "headers": [], "rows": []}
    headers = rows[0]
    body = rows[1:]
    width = len(headers)
    normalized_body = [
        (r + [""] * (width - len(r)))[:width] for r in body
    ]
    return {"type": "table", "headers": headers, "rows": normalized_body}


def parse_markdown_table(lines: list[str]) -> dict[str, Any]:
    """Parse Markdown pipe-table lines into a structured table dict."""
    parsed_rows: list[list[str]] = []
    for idx, line in enumerate(lines):
        if idx == 1 and _PIPE_SEP_RE.match(line):
            continue
        m = _PIPE_ROW_RE.match(line)
        if not m:
            continue
        cells = [c.strip() for c in m.group(1).split("|")]
        parsed_rows.append(cells)
    if not parsed_rows:
        return {"type": "table", "headers": [], "rows": []}
    headers = parsed_rows[0]
    width = len(headers)
    body = [(r + [""] * (width - len(r)))[:width] for r in parsed_rows[1:]]
    return {"type": "table", "headers": headers, "rows": body}


def _looks_like_csv_block(lines: list[str]) -> bool:
    if len(lines) < 2:
        return False
    col_counts: list[int] = []
    for line in lines:
        s = line.strip()
        if not s or s.startswith(("#", "![", "$$")) or "|" in line or _BULLET_RE.match(line):
            return False
        if "," not in line:
            return False
        parsed = next(csv.reader([line]))
        col_counts.append(len(parsed))
    return len(set(col_counts)) == 1 and col_counts[0] >= 2


def _extract_inline_math_segments(text: str) -> tuple[list[dict[str, Any]], int]:
    """Split text into plain and inline OMML math segments, repairing stray delimiters."""
    segments: list[dict[str, Any]] = []
    repaired_count = 0
    i = 0
    buf: list[str] = []
    n = len(text)
    while i < n:
        if text[i] == "$":
            if i + 1 < n and text[i + 1] == "$":
                end = text.find("$$", i + 2)
                step = 2
            else:
                end = text.find("$", i + 1)
                step = 1
            if end != -1:
                if buf:
                    segments.append({"kind": "text", "value": "".join(buf)})
                    buf = []
                raw_math = text[i + step : end]
                cleaned, was_repaired = sanitize_latex(raw_math)
                if was_repaired:
                    repaired_count += 1
                segments.append({
                    "kind": "math",
                    "latex": cleaned,
                    "display": step == 2,
                    "omml": latex_to_omml(cleaned, display=(step == 2)),
                })
                i = end + step
                continue
            else:
                # Unclosed $ delimiter: strip stray $ and treat remainder as repaired math if it has TeX commands
                repaired_count += 1
                rest = text[i + step :].strip()
                if "\\" in rest or "^" in rest or "_" in rest:
                    if buf:
                        segments.append({"kind": "text", "value": "".join(buf)})
                        buf = []
                    cleaned, _ = sanitize_latex(rest)
                    segments.append({
                        "kind": "math",
                        "latex": cleaned,
                        "display": False,
                        "omml": latex_to_omml(cleaned, display=False),
                    })
                    return segments, repaired_count
                buf.append(rest)
                return segments + ([{"kind": "text", "value": "".join(buf)}] if buf else []), repaired_count
        buf.append(text[i])
        i += 1
    if buf:
        segments.append({"kind": "text", "value": "".join(buf)})
    return segments, repaired_count


def parse_study_notes(source: str | dict[str, Any]) -> dict[str, Any]:
    """Parse structured Markdown or JSON study notes into a sanitized internal representation."""
    if isinstance(source, dict):
        title = str(source.get("title") or "Study Guide")
        sections = source.get("sections") or []
        return {
            "title": title,
            "sections": sections,
            "sanitized_csv_count": 0,
            "repaired_latex_count": 0,
        }

    text = source.strip()
    if text.startswith("{"):
        try:
            loaded = json.loads(text)
            if isinstance(loaded, dict):
                return parse_study_notes(loaded)
        except json.JSONDecodeError:
            pass

    lines = source.splitlines()
    title = "Study Guide"
    sections: list[dict[str, Any]] = []
    current_section: dict[str, Any] = {"heading": "Overview", "level": 1, "blocks": []}
    sanitized_csv_count = 0
    repaired_latex_count = 0

    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue

        # Fenced CSV block
        if stripped.lower().startswith("```csv"):
            j = i + 1
            csv_lines: list[str] = []
            while j < n and not lines[j].strip().startswith("```"):
                csv_lines.append(lines[j])
                j += 1
            table = parse_csv_table("\n".join(csv_lines))
            current_section["blocks"].append(table)
            sanitized_csv_count += 1
            i = j + 1
            continue

        # Display math block $$...$$
        if stripped.startswith("$$"):
            if stripped.endswith("$$") and len(stripped) > 4:
                expr = stripped[2:-2].strip()
                i += 1
            else:
                j = i + 1
                math_lines = [stripped[2:]]
                while j < n and "$$" not in lines[j]:
                    math_lines.append(lines[j])
                    j += 1
                if j < n:
                    end_part = lines[j].split("$$", 1)[0]
                    math_lines.append(end_part)
                    i = j + 1
                else:
                    repaired_latex_count += 1
                    i = j
                expr = "\n".join(math_lines).strip()
            cleaned, was_repaired = sanitize_latex(expr)
            if was_repaired:
                repaired_latex_count += 1
            current_section["blocks"].append({
                "type": "math_block",
                "latex": cleaned,
                "omml": latex_to_omml(cleaned, display=True),
            })
            continue

        # Heading
        hm = _HEADING_RE.match(stripped)
        if hm:
            level = len(hm.group(1))
            heading_text = hm.group(2).strip()
            if level == 1 and not sections and not current_section["blocks"] and title == "Study Guide":
                title = heading_text
                current_section["heading"] = heading_text
            else:
                if current_section["blocks"] or current_section["heading"] != "Overview":
                    sections.append(current_section)
                current_section = {"heading": heading_text, "level": level, "blocks": []}
            i += 1
            continue

        # Markdown pipe table
        if _PIPE_ROW_RE.match(line):
            j = i
            tbl_lines: list[str] = []
            while j < n and (_PIPE_ROW_RE.match(lines[j]) or _PIPE_SEP_RE.match(lines[j])):
                tbl_lines.append(lines[j])
                j += 1
            current_section["blocks"].append(parse_markdown_table(tbl_lines))
            i = j
            continue

        # Raw CSV lines outside fence
        j = i
        raw_csv_lines: list[str] = []
        while j < n and lines[j].strip() and "," in lines[j] and not lines[j].strip().startswith("#"):
            raw_csv_lines.append(lines[j])
            j += 1
        if _looks_like_csv_block(raw_csv_lines):
            current_section["blocks"].append(parse_csv_table("\n".join(raw_csv_lines)))
            sanitized_csv_count += 1
            i = j
            continue

        # Image slot (Markdown image or standalone SOURCE_IMAGE_N)
        im = _IMAGE_MD_RE.match(stripped)
        if im:
            slot_match = _SLOT_IMAGE_RE.search(im.group(2)) or _SLOT_IMAGE_RE.search(im.group(1))
            slot_id = f"SOURCE_IMAGE_{slot_match.group(1)}" if slot_match else im.group(2)
            current_section["blocks"].append({
                "type": "image_slot",
                "slot": slot_id,
                "alt": im.group(1).strip(),
                "path": None,
                "resolved": False,
            })
            i += 1
            continue
        if _SLOT_IMAGE_RE.fullmatch(stripped):
            current_section["blocks"].append({
                "type": "image_slot",
                "slot": stripped,
                "alt": stripped,
                "path": None,
                "resolved": False,
            })
            i += 1
            continue

        # Bullet item
        bm = _BULLET_RE.match(line)
        if bm:
            segs, rep = _extract_inline_math_segments(bm.group(1))
            repaired_latex_count += rep
            current_section["blocks"].append({
                "type": "bullet",
                "text": bm.group(1),
                "segments": segs,
            })
            i += 1
            continue

        # Paragraph
        segs, rep = _extract_inline_math_segments(stripped)
        repaired_latex_count += rep
        block: dict[str, Any] = {
            "type": "paragraph",
            "text": stripped,
            "segments": segs,
        }
        slot_in_para = _SLOT_IMAGE_RE.search(stripped)
        if slot_in_para:
            block["image_slot"] = f"SOURCE_IMAGE_{slot_in_para.group(1)}"
        current_section["blocks"].append(block)
        i += 1

    if current_section["blocks"] or not sections:
        sections.append(current_section)

    return {
        "title": title,
        "sections": sections,
        "sanitized_csv_count": sanitized_csv_count,
        "repaired_latex_count": repaired_latex_count,
    }


def _normalize_slide_manifest(
    slide_manifest: dict[str, Any] | list[dict[str, Any]] | None,
) -> dict[str, dict[str, Any]]:
    """Normalize slide indexer JSON manifest into a slot-keyed dict."""
    if not slide_manifest:
        return {}
    mapping: dict[str, dict[str, Any]] = {}
    if isinstance(slide_manifest, dict):
        items = slide_manifest.get("slots") or slide_manifest.get("images") or slide_manifest.get("slides")
        if isinstance(items, list):
            for entry in items:
                if isinstance(entry, dict):
                    key = str(entry.get("slot") or entry.get("id") or "")
                    if key:
                        mapping[key] = entry
        if isinstance(slide_manifest.get("figures"), list):
            for idx, entry in enumerate(slide_manifest["figures"], start=1):
                if isinstance(entry, dict):
                    fig_key = str(entry.get("figure_id") or entry.get("id") or "")
                    if fig_key:
                        mapping.setdefault(fig_key, entry)
                    mapping.setdefault(f"SOURCE_IMAGE_{idx}", entry)
        for k, v in slide_manifest.items():
            if k.startswith("SOURCE_IMAGE_") and isinstance(v, (dict, str)):
                mapping[k] = v if isinstance(v, dict) else {"path": v}
    elif isinstance(slide_manifest, list):
        for entry in slide_manifest:
            if isinstance(entry, dict):
                key = str(entry.get("slot") or entry.get("id") or "")
                if key:
                    mapping[key] = entry
    return mapping


def resolve_source_image_slots(
    doc: dict[str, Any],
    slide_manifest: dict[str, Any] | list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Resolve SOURCE_IMAGE_N slots in parsed study notes using a slide indexer manifest."""
    manifest_map = _normalize_slide_manifest(slide_manifest)
    resolved: list[dict[str, Any]] = []
    unresolved: list[str] = []

    for sec in doc.get("sections", []):
        for blk in sec.get("blocks", []):
            slot = blk.get("slot") or blk.get("image_slot")
            if not slot:
                continue
            entry = manifest_map.get(slot)
            if entry:
                img_path = entry.get("image_path") or entry.get("path") or ""
                blk["path"] = img_path
                blk["slide_number"] = entry.get("slide_number")
                blk["caption"] = entry.get("caption") or blk.get("alt") or slot
                blk["resolved"] = True
                resolved.append({"slot": slot, "path": img_path, "slide_number": entry.get("slide_number")})
            else:
                blk["resolved"] = False
                unresolved.append(slot)

    doc["resolved_images"] = resolved
    doc["unresolved_images"] = unresolved
    return doc


def format_anki_paper_cards(doc: dict[str, Any]) -> list[dict[str, Any]]:
    """Build Anki Paper Q&A card structures from parsed study notes."""
    cards: list[dict[str, Any]] = []
    for sec in doc.get("sections", []):
        heading = sec.get("heading", "Topic")
        front_cues: list[str] = [heading]
        back_blocks: list[dict[str, Any]] = []
        for blk in sec.get("blocks", []):
            btype = blk.get("type")
            if btype == "bullet":
                txt = blk.get("text", "")
                if ":" in txt:
                    q_part, a_part = txt.split(":", 1)
                    cards.append({
                        "deck_section": heading,
                        "front": f"{heading}: {q_part.strip()}",
                        "back": a_part.strip(),
                        "blocks": [blk],
                    })
                    continue
            back_blocks.append(blk)
        if back_blocks:
            cards.append({
                "deck_section": heading,
                "front": " | ".join(front_cues),
                "back": f"{len(back_blocks)} study block(s)",
                "blocks": back_blocks,
            })
    return cards


def compile_study_guide(
    source: str | dict[str, Any],
    layout_mode: str = "standard",
    slide_manifest: dict[str, Any] | list[dict[str, Any]] | None = None,
    output_docx: Path | None = None,
) -> dict[str, Any]:
    """Parse, sanitize, resolve slots, and optionally compile a study guide to DOCX."""
    if layout_mode not in VALID_LAYOUT_MODES:
        raise ValueError(f"Unsupported layout_mode '{layout_mode}'. Choose from: {', '.join(VALID_LAYOUT_MODES)}")

    doc = parse_study_notes(source)
    resolve_source_image_slots(doc, slide_manifest)
    doc["layout_mode"] = layout_mode

    omml_blocks: list[str] = []
    tables: list[dict[str, Any]] = []
    for sec in doc.get("sections", []):
        for blk in sec.get("blocks", []):
            if blk.get("type") == "math_block" and blk.get("omml"):
                omml_blocks.append(blk["omml"])
            elif blk.get("type") == "table":
                tables.append(blk)
            for seg in blk.get("segments", []):
                if seg.get("kind") == "math" and seg.get("omml"):
                    omml_blocks.append(seg["omml"])

    anki_cards = format_anki_paper_cards(doc) if layout_mode == "anki_paper" else []

    docx_written: str | None = None
    if output_docx is not None:
        docx_written = str(compile_to_docx(doc, output_docx, layout_mode=layout_mode))

    return {
        "title": doc["title"],
        "layout_mode": layout_mode,
        "sections": doc["sections"],
        "anki_cards": anki_cards,
        "omml_blocks": omml_blocks,
        "tables": tables,
        "resolved_images": doc.get("resolved_images", []),
        "unresolved_images": doc.get("unresolved_images", []),
        "sanitized_csv_count": doc.get("sanitized_csv_count", 0),
        "repaired_latex_count": doc.get("repaired_latex_count", 0),
        "docx_path": docx_written,
    }


def _append_segments_to_paragraph(p: Any, segments: list[dict[str, Any]], parse_xml: Any) -> None:
    for seg in segments:
        if seg.get("kind") == "math":
            omml_xml = seg.get("omml") or (
                latex_to_omml(str(seg.get("latex", "")), display=bool(seg.get("display", False)))
                if seg.get("latex")
                else ""
            )
            if omml_xml:
                p._p.append(parse_xml(omml_xml))
            else:
                p.add_run(str(seg.get("latex") or ""))
        else:
            p.add_run(str(seg.get("value", "")))


def _render_block_into_cell(cell: Any, blk: dict[str, Any], parse_xml: Any, first: bool) -> None:
    p = cell.paragraphs[0] if first else cell.add_paragraph()
    btype = blk.get("type")
    if btype == "math_block":
        omml_xml = blk.get("omml") or (
            latex_to_omml(str(blk.get("latex", "")), display=True) if blk.get("latex") else ""
        )
        if omml_xml:
            p._p.append(parse_xml(omml_xml))
        elif blk.get("text"):
            p.add_run(str(blk["text"]))
    elif btype == "table":
        headers = blk.get("headers", [])
        rows = blk.get("rows", [])
        lines = []
        if headers:
            lines.append(" | ".join(str(h) for h in headers))
        for row in rows:
            capped = row[: len(headers)] if headers else row
            lines.append(" | ".join(str(v) for v in capped))
        p.add_run("\n".join(lines))
    elif btype == "image_slot":
        p.add_run(f"[Image: {blk.get('caption') or blk.get('slot') or ''}]")
    elif blk.get("segments"):
        _append_segments_to_paragraph(p, blk["segments"], parse_xml)
    else:
        p.add_run(str(blk.get("text") or ""))


def compile_to_docx(
    doc: dict[str, Any],
    output_path: Path,
    layout_mode: str = "standard",
) -> Path:
    """Write a compiled study guide dict to a .docx file using lazy-imported python-docx."""
    try:
        import docx  # type: ignore[import-not-found]
        from docx.oxml import parse_xml  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "python-docx is required for DOCX compilation. Install with: pip install python-docx"
        ) from exc

    word_doc = docx.Document()
    word_doc.add_heading(doc.get("title", "Study Guide"), level=0)

    if layout_mode == "anki_paper":
        cards = format_anki_paper_cards(doc)
        table = word_doc.add_table(rows=1, cols=2)
        hdr = table.rows[0].cells
        hdr[0].text = "Front (Cue / Question)"
        hdr[1].text = "Back (Answer / Mechanism)"
        for card in cards:
            row_cells = table.add_row().cells
            row_cells[0].text = str(card.get("front") or "")
            blocks = card.get("blocks") or []
            back_text = str(card.get("back") or "")
            if blocks and re.fullmatch(r"\d+\s+study\s+block\(s\)", back_text):
                for b_idx, blk in enumerate(blocks):
                    _render_block_into_cell(row_cells[1], blk, parse_xml, first=(b_idx == 0))
            elif "$" in back_text:
                segs, _ = _extract_inline_math_segments(back_text)
                _append_segments_to_paragraph(row_cells[1].paragraphs[0], segs, parse_xml)
            else:
                row_cells[1].text = back_text
    else:
        for sec in doc.get("sections", []):
            lvl = min(max(int(sec.get("level", 1)), 1), 4)
            word_doc.add_heading(sec.get("heading", "Section"), level=lvl)
            for blk in sec.get("blocks", []):
                btype = blk.get("type")
                if btype == "math_block":
                    p = word_doc.add_paragraph()
                    omml_xml = blk.get("omml") or (
                        latex_to_omml(str(blk.get("latex", "")), display=True)
                        if blk.get("latex")
                        else ""
                    )
                    if omml_xml:
                        p._p.append(parse_xml(omml_xml))
                    elif blk.get("text"):
                        p.add_run(str(blk["text"]))
                elif btype == "table":
                    headers = blk.get("headers", [])
                    rows = blk.get("rows", [])
                    if headers:
                        t = word_doc.add_table(rows=1 + len(rows), cols=len(headers))
                        for c_idx, h_text in enumerate(headers):
                            t.rows[0].cells[c_idx].text = str(h_text)
                        for r_idx, row in enumerate(rows, start=1):
                            for c_idx, val in enumerate(row[: len(headers)]):
                                t.rows[r_idx].cells[c_idx].text = str(val)
                elif btype == "image_slot":
                    img_path = blk.get("path")
                    if img_path and Path(img_path).is_file():
                        word_doc.add_picture(str(img_path))
                    else:
                        word_doc.add_paragraph(f"[Image: {blk.get('caption') or blk.get('slot')}]")
                else:
                    p = word_doc.add_paragraph(style="List Bullet" if btype == "bullet" else None)
                    _append_segments_to_paragraph(p, blk.get("segments", []), parse_xml)

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    word_doc.save(str(out))
    return out


# ---------------------------------------------------------------------------
# Hybrid Retrieval (bm25s + FastEmbed RRF with stdlib fallback) + Pass 2 Patch
# ---------------------------------------------------------------------------

def check_retrieval_dependencies() -> dict[str, Any]:
    """Check whether optional bm25s and fastembed libraries are available."""
    available: dict[str, bool] = {}
    for pkg in ("bm25s", "fastembed"):
        try:
            __import__(pkg)
            available[pkg] = True
        except ImportError:
            available[pkg] = False
    missing = [k for k, v in available.items() if not v]
    guidance = (
        f"Optional local CPU hybrid retrieval packages missing ({', '.join(missing)}). "
        f"Install with: pip install {' '.join(missing)}"
        if missing
        else "All optional hybrid retrieval packages installed."
    )
    return {"available": available, "missing": missing, "guidance": guidance}


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _stdlib_rank(query: str, corpus_texts: list[str]) -> list[tuple[int, float]]:
    """Deterministic stdlib token-overlap + TF-IDF-style fallback scorer."""
    q_tokens = set(_tokenize(query))
    if not q_tokens or not corpus_texts:
        return [(idx, 0.0) for idx in range(len(corpus_texts))]

    doc_tokens = [_tokenize(txt) for txt in corpus_texts]
    n_docs = len(doc_tokens)
    df: dict[str, int] = {}
    for toks in doc_tokens:
        for tok in set(toks):
            df[tok] = df.get(tok, 0) + 1

    scores: list[tuple[int, float]] = []
    q_norm = sum(math.log((n_docs + 1) / (df.get(t, 0) + 1)) + 1.0 for t in q_tokens)
    for idx, toks in enumerate(doc_tokens):
        if not toks:
            scores.append((idx, 0.0))
            continue
        tok_set = set(toks)
        matched = q_tokens & tok_set
        if not matched:
            scores.append((idx, 0.0))
            continue
        weighted = sum(math.log((n_docs + 1) / (df.get(t, 0) + 1)) + 1.0 for t in matched)
        score = min(1.0, weighted / max(q_norm, 1e-9))
        scores.append((idx, round(score, 4)))
    scores.sort(key=lambda item: item[1], reverse=True)
    return scores


def hybrid_retrieve(
    query: str,
    corpus: list[dict[str, Any]],
    top_k: int = 5,
    rrf_k: int = 60,
    force_stdlib: bool = False,
) -> list[dict[str, Any]]:
    """Retrieve top_k corpus items using bm25s + FastEmbed RRF, or stdlib fallback."""
    if not corpus:
        return []

    corpus_texts = [
        " ".join(
            str(item.get(field) or "")
            for field in ("text", "caption", "title", "ocr_text", "slot", "keywords")
        ).strip()
        for item in corpus
    ]

    if not force_stdlib:
        try:
            import bm25s  # type: ignore[import-not-found]
            from fastembed import TextEmbedding  # type: ignore[import-not-found]

            retriever = bm25s.BM25()
            tokenized_corpus = bm25s.tokenize(corpus_texts, show_progress=False)
            retriever.index(tokenized_corpus, show_progress=False)
            bm25_docs, _ = retriever.retrieve(
                bm25s.tokenize([query], show_progress=False), k=len(corpus)
            )
            bm25_ranks = {int(doc_idx): rank + 1 for rank, doc_idx in enumerate(bm25_docs[0])}

            embedder = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
            doc_vecs = list(embedder.embed(corpus_texts))
            q_vec = list(embedder.embed([query]))[0]
            dense_scores = []
            for idx, dv in enumerate(doc_vecs):
                dot = float(sum(a * b for a, b in zip(q_vec, dv)))
                dense_scores.append((idx, dot))
            dense_scores.sort(key=lambda x: x[1], reverse=True)
            dense_ranks = {idx: rank + 1 for rank, (idx, _) in enumerate(dense_scores)}

            max_rrf = 2.0 / (rrf_k + 1)
            combined: list[dict[str, Any]] = []
            for idx, item in enumerate(corpus):
                rrf = (1.0 / (rrf_k + bm25_ranks.get(idx, len(corpus) + 1))) + (
                    1.0 / (rrf_k + dense_ranks.get(idx, len(corpus) + 1))
                )
                conf = round(min(1.0, rrf / max_rrf), 4)
                combined.append({**item, "confidence": conf, "engine": "bm25s+fastembed_rrf"})
            combined.sort(key=lambda x: x["confidence"], reverse=True)
            return combined[:top_k]
        except ImportError:
            pass

    ranked = _stdlib_rank(query, corpus_texts)
    results: list[dict[str, Any]] = []
    for idx, score in ranked[:top_k]:
        results.append({**corpus[idx], "confidence": score, "engine": "stdlib_fallback"})
    return results


def _manifest_to_corpus(
    slide_manifest: dict[str, Any] | list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    if not slide_manifest:
        return []
    if isinstance(slide_manifest, list):
        return [dict(item) for item in slide_manifest if isinstance(item, dict)]
    items = slide_manifest.get("slides") or slide_manifest.get("slots") or slide_manifest.get("images")
    if isinstance(items, list):
        return [dict(item) for item in items if isinstance(item, dict)]
    corpus: list[dict[str, Any]] = []
    for k, v in slide_manifest.items():
        if isinstance(v, dict):
            corpus.append({"slot": k, **v})
        elif isinstance(v, str):
            corpus.append({"slot": k, "path": v})
    return corpus


def build_pass2_patch_payload(
    study_text: str,
    slide_manifest: dict[str, Any] | list[dict[str, Any]] | None = None,
    confidence_threshold: float = AF3_CONFIDENCE_THRESHOLD,
    top_k: int = 3,
    force_stdlib: bool = False,
) -> dict[str, Any]:
    """Build a compact Gemini Pass 2 JSON patch payload strictly for flagged slots."""
    corpus = _manifest_to_corpus(slide_manifest)
    lines = study_text.splitlines()
    patches: list[dict[str, Any]] = []
    below_threshold_slots: list[dict[str, Any]] = []
    skipped_clean_lines = 0

    for line_no, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()
        if not line:
            continue

        slot_types: list[str] = []
        if _SLOT_CHECK_SLIDE_RE.search(line):
            slot_types.append("CHECK_SLIDE")
        if _SLOT_UNVERIFIED_RE.search(line):
            slot_types.append("UNVERIFIED")
        img_matches = _SLOT_IMAGE_RE.findall(line)
        for img_num in img_matches:
            slot_types.append(f"SOURCE_IMAGE_{img_num}")

        if not slot_types:
            skipped_clean_lines += 1
            continue

        # Exact slot match shortcut for SOURCE_IMAGE_N if present in corpus
        candidates: list[dict[str, Any]] = []
        for img_num in img_matches:
            target_slot = f"SOURCE_IMAGE_{img_num}"
            for entry in corpus:
                if entry.get("slot") == target_slot or entry.get("id") == target_slot:
                    candidates.append({**entry, "confidence": float(entry.get("confidence", 1.0)), "engine": "manifest_exact"})

        if not candidates and corpus:
            cleaned_query = _SLOT_CHECK_SLIDE_RE.sub("", _SLOT_UNVERIFIED_RE.sub("", line)).strip()
            candidates = hybrid_retrieve(
                cleaned_query or line, corpus, top_k=top_k, force_stdlib=force_stdlib
            )

        best_conf = max((float(c.get("confidence", 0.0)) for c in candidates), default=0.0)
        slot_record = {
            "line": line_no,
            "slot_types": slot_types,
            "source_text": line,
            "best_confidence": round(best_conf, 4),
            "candidates": candidates[:top_k],
        }
        if best_conf >= confidence_threshold:
            slot_record["status"] = "ready"
            patches.append(slot_record)
        else:
            slot_record["status"] = "below_threshold"
            below_threshold_slots.append(slot_record)

    return {
        "schema_version": "pass2_patch_v1",
        "confidence_threshold": confidence_threshold,
        "total_flagged_slots": len(patches) + len(below_threshold_slots),
        "patches": patches,
        "below_threshold_slots": below_threshold_slots,
        "skipped_clean_lines": skipped_clean_lines,
    }


# ---------------------------------------------------------------------------
# BSS-030 Dual-Format Cheat Sheet Generator & Exam-Compliance Linter
# ---------------------------------------------------------------------------

def lint_exam_compliance(content: str) -> dict[str, Any]:
    """Reject worked numerical examples, numeric diagram values, and past-exam tags."""
    violations: list[dict[str, Any]] = []
    for line_no, raw_line in enumerate(content.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        # Strip valid (FS Pg. X) tags before checking numeric diagram values
        sanitized_for_diag = _FS_PAGE_TAG_RE.sub("", line)

        for rule_name, pattern, msg in (
            ("worked_numerical_example", _WORKED_EXAMPLE_RE, "Worked numerical examples are prohibited on closed-format Cheat Sheets."),
            ("past_exam_tag", _PAST_EXAM_TAG_RE, "Past-exam tags (e.g. MT1 Q3, Final Q1) are prohibited."),
            ("numeric_diagram_value", _DIAGRAM_NUMERIC_RE, "Numeric diagram values and dimensioned units are prohibited."),
        ):
            for match in pattern.finditer(sanitized_for_diag if rule_name == "numeric_diagram_value" else line):
                violations.append({
                    "rule": rule_name,
                    "match": match.group(0),
                    "line": line_no,
                    "message": msg,
                })

    return {
        "compliant": len(violations) == 0,
        "violation_count": len(violations),
        "violations": violations,
    }


lint_uottawa_exam_compliance = lint_exam_compliance


def _escape_latex_text(text: str) -> str:
    """Escape LaTeX special characters outside inline $...$ math spans."""
    parts = re.split(r"(\$[^$]+\$)", text)
    escaped: list[str] = []
    for part in parts:
        if part.startswith("$") and part.endswith("$"):
            escaped.append(part)
        else:
            out = (
                part.replace("\\", "\\textbackslash{}")
                .replace("&", "\\&")
                .replace("%", "\\%")
                .replace("#", "\\#")
                .replace("_", "\\_")
            )
            escaped.append(out)
    return "".join(escaped)


def cheat_sheet_filename(course_code: str, mode: str) -> str:
    """Return canonical Cheat Sheet PDF filename for the requested mode."""
    safe_code = re.sub(r"[^A-Za-z0-9_-]+", "_", course_code.strip() or "COURSE").strip("_")
    if mode == "digital":
        return f"{safe_code}_Final_Exam_Cheat_Sheet_Digital.pdf"
    if mode == "print_default":
        return f"{safe_code}_Final_Exam_Cheat_Sheet_Print_Ready_2Page.pdf"
    if mode == "print_standalone":
        return f"{safe_code}_Standalone_Print_Ready_2Page.pdf"
    raise ValueError(f"Unsupported Cheat Sheet mode '{mode}'. Choose from: {', '.join(VALID_CHEAT_SHEET_MODES)}")


def generate_cheat_sheet(
    course_code: str,
    sections: list[dict[str, Any]],
    mode: str = "print_default",
    output_dir: Path | None = None,
    title: str | None = None,
    enforce_compliance: bool = True,
    compile_pdf: bool = False,
    accent_hex: str = "#1A73E8",
) -> dict[str, Any]:
    """Generate BSS-030 Cheat Sheet LaTeX (and optionally PDF) across 3 supported modes."""
    if mode not in VALID_CHEAT_SHEET_MODES:
        raise ValueError(f"Unsupported Cheat Sheet mode '{mode}'. Choose from: {', '.join(VALID_CHEAT_SHEET_MODES)}")

    clean_accent = str(accent_hex or "#1A73E8").strip().lstrip("#").upper()
    if not re.fullmatch(r"[0-9A-F]{6}", clean_accent):
        raise ValueError(f"Invalid accent_hex color '{accent_hex}'. Expected a 6-digit hex color like #1A73E8.")

    if not isinstance(sections, list):
        raise ValueError("Cheat Sheet sections must be a list of section objects.")
    flat_lines: list[str] = []
    for idx, sec in enumerate(sections):
        if not isinstance(sec, dict):
            raise ValueError(f"Cheat Sheet section at index {idx} must be a dict object.")
        if "items" in sec and sec["items"] is not None and not isinstance(sec["items"], list):
            raise ValueError(f"Cheat Sheet section at index {idx} field 'items' must be a list.")
        flat_lines.append(str(sec.get("title") or ""))
        for item in sec.get("items") or []:
            flat_lines.append(str(item))
        if sec.get("note"):
            flat_lines.append(str(sec["note"]))
    lint_result = lint_exam_compliance("\n".join(flat_lines))
    if enforce_compliance and not lint_result["compliant"]:
        raise ValueError(
            f"Exam-compliance check failed with {lint_result['violation_count']} violation(s): "
            + "; ".join(f"{v['rule']}('{v['match']}') at line {v['line']}" for v in lint_result["violations"])
        )

    sheet_title = title or f"{course_code} Final Exam Cheat Sheet"
    pdf_name = cheat_sheet_filename(course_code, mode)
    tex_name = pdf_name[:-4] + ".tex"

    if mode == "digital":
        geometry_opts = "letterpaper, portrait, left=10mm, right=10mm, top=10mm, bottom=10mm"
        cols = 2
        body_pt = "8.5pt"
        body_lead = "10.0pt"
        note_pt = "6.5pt"
        note_lead = "7.5pt"
        fill_pct = 0
        slate_rule = "1.5pt"
        garnet_rule = "1.35pt"
    else:
        # print_default and print_standalone share 2-page 3-column Letter Landscape geometry
        geometry_opts = "letterpaper, landscape, left=4.5mm, right=4.5mm, top=4.2mm, bottom=4.2mm"
        cols = 3
        body_pt = "6.45pt"
        body_lead = "7.4pt"
        note_pt = "4.85pt"
        note_lead = "5.6pt"
        fill_pct = 0
        slate_rule = "1.5pt"
        garnet_rule = "1.35pt"

    preamble = [
        "\\documentclass{article}",
        f"\\usepackage[{geometry_opts}]{{geometry}}",
        "\\usepackage{multicol}",
        "\\usepackage{xcolor}",
        "\\usepackage{amsmath,amssymb}",
        "\\usepackage{tcolorbox}",
        "\\tcbuselibrary{skins}",
        f"\\definecolor{{AccentColor}}{{HTML}}{{{clean_accent}}}",
        "\\definecolor{Slate}{HTML}{4A5568}",
        "\\definecolor{MutedGray}{HTML}{6B7280}",
        "\\setlength{\\columnsep}{3.5mm}",
        "\\setlength{\\columnseprule}{0.5pt}",
        "\\renewcommand{\\columnseprulecolor}{\\color{MutedGray}}",
        "\\pagestyle{empty}",
        "\\newcommand{\\csnote}[1]{{\\fontsize{" + note_pt + "}{" + note_lead + "}\\selectfont\\itshape\\color{MutedGray} #1}}",
        "\\newtcolorbox{slatetitlebox}{colback=white,colframe=Slate,boxrule=" + slate_rule + ",arc=0pt,left=2pt,right=2pt,top=2pt,bottom=2pt,sharp corners}",
        "\\newtcolorbox{accentsec}[1]{colback=white,colframe=AccentColor,boxrule=" + garnet_rule + ",arc=0pt,left=2pt,right=2pt,top=1.5pt,bottom=1.5pt,title={\\textbf{#1}},coltitle=AccentColor,colbacktitle=white,attach title to upper={\\par\\vspace{1pt}},sharp corners}",
        "\\begin{document}",
        f"\\fontsize{{{body_pt}}}{{{body_lead}}}\\selectfont",
    ]

    body_lines: list[str] = []
    if mode == "digital":
        body_lines.append("\\begin{slatetitlebox}")
        body_lines.append(f"\\textbf{{{_escape_latex_text(sheet_title)}}} \\hfill \\textit{{Digital Virtual Mode}}")
        body_lines.append("\\end{slatetitlebox}")
        body_lines.append(f"\\begin{{multicols}}{{{cols}}}")
        for sec in sections:
            body_lines.extend(_render_latex_section(sec))
        body_lines.append("\\end{multicols}")
    else:
        # 2-Page 3-Column Letter Landscape:
        # Slate title box isolated in top-left of Col 1 on BOTH pages, pushing Cols 2 & 3 flush to top.
        midpoint = max(1, (len(sections) + 1) // 2)
        pages = [sections[:midpoint], sections[midpoint:]]
        for p_idx, page_secs in enumerate(pages, start=1):
            if p_idx > 1:
                body_lines.append("\\newpage")
            body_lines.append(f"\\begin{{multicols}}{{{cols}}}")
            body_lines.append("\\begin{slatetitlebox}")
            mode_label = "Print-Ready Zero-Redundancy" if mode == "print_default" else "Standalone Print-Ready"
            body_lines.append(
                f"\\textbf{{{_escape_latex_text(sheet_title)}}} (Page {p_idx}/2) \\\\ \\csnote{{{mode_label}}}"
            )
            body_lines.append("\\end{slatetitlebox}")
            for sec in page_secs:
                body_lines.extend(_render_latex_section(sec))
            body_lines.append("\\end{multicols}")

    tex_source = "\n".join(preamble + body_lines + ["\\end{document}", ""])

    tex_path: Path | None = None
    pdf_path: Path | None = None
    pdf_compiled = False
    pdf_message = "LaTeX generated (PDF compilation not requested)."

    if output_dir is not None:
        out_dir = Path(output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        tex_path = out_dir / tex_name
        tex_path.write_text(tex_source, encoding="utf-8")
        if compile_pdf:
            pdflatex = shutil.which("pdflatex") or shutil.which("xelatex")
            if pdflatex:
                try:
                    proc = subprocess.run(
                        [pdflatex, "-interaction=nonstopmode", "-output-directory", str(out_dir), str(tex_path)],
                        capture_output=True,
                        text=True,
                        timeout=60,
                    )
                    candidate_pdf = out_dir / pdf_name
                    if proc.returncode == 0 and candidate_pdf.is_file():
                        pdf_path = candidate_pdf
                        pdf_compiled = True
                        pdf_message = f"Compiled PDF: {candidate_pdf}"
                    else:
                        pdf_message = f"LaTeX compiler failed (exit {proc.returncode})."
                except subprocess.TimeoutExpired:
                    pdf_message = "LaTeX compiler timed out after 60s; wrote .tex source only."
                except OSError as exc:
                    pdf_message = f"LaTeX compiler failed to execute ({exc}); wrote .tex source only."
            else:
                pdf_message = "No pdflatex/xelatex found on PATH; wrote .tex source only."

    return {
        "mode": mode,
        "course_code": course_code,
        "filename": pdf_name,
        "tex_filename": tex_name,
        "tex_path": str(tex_path) if tex_path else None,
        "pdf_path": str(pdf_path) if pdf_path else None,
        "pdf_compiled": pdf_compiled,
        "pdf_message": pdf_message,
        "lint": lint_result,
        "geometry": {
            "columns": cols,
            "body_font": body_pt,
            "note_font": note_pt,
            "solid_fill_pct": fill_pct,
            "accent_hex": f"#{clean_accent}",
            "slate_title_border": slate_rule,
            "accent_section_border": garnet_rule,
            "margins_mm": {"left": 4.5, "right": 4.5, "top": 4.2, "bottom": 4.2} if mode != "digital" else {"left": 10.0, "right": 10.0, "top": 10.0, "bottom": 10.0},
        },
        "tex_source": tex_source,
    }


def _render_latex_section(sec: dict[str, Any]) -> list[str]:
    title = _escape_latex_text(str(sec.get("title") or "Section"))
    lines = [f"\\begin{{accentsec}}{{{title}}}"]
    for item in sec.get("items", []):
        lines.append(f"\\noindent {_escape_latex_text(str(item))} \\\\")
    if sec.get("note"):
        lines.append(f"\\csnote{{{_escape_latex_text(str(sec['note']))}}}")
    lines.append("\\end{accentsec}")
    lines.append("\\noindent\\textcolor{MutedGray}{\\rule{\\linewidth}{0.35pt}}")
    return lines


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Study Guide, OMML Math/Table Compiler, Pass 2 Patcher, and BSS-030 Cheat Sheet Generator."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_compile = sub.add_parser("compile", help="Compile Markdown/JSON study notes.")
    p_compile.add_argument("--input", required=True, help="Path to Markdown or JSON study notes.")
    p_compile.add_argument("--layout", choices=VALID_LAYOUT_MODES, default="standard")
    p_compile.add_argument("--manifest", help="Optional slide indexer JSON manifest.")
    p_compile.add_argument("--docx", help="Optional output .docx path.")
    p_compile.add_argument("--json-out", help="Optional output JSON report path.")

    p_patch = sub.add_parser("pass2-patch", help="Generate Gemini Pass 2 JSON patch payload.")
    p_patch.add_argument("--input", required=True, help="Path to study notes Markdown/text.")
    p_patch.add_argument("--manifest", help="Optional slide indexer JSON manifest.")
    p_patch.add_argument("--threshold", type=float, default=AF3_CONFIDENCE_THRESHOLD)
    p_patch.add_argument("--output", help="Optional output JSON path.")

    p_cs = sub.add_parser("cheat-sheet", help="Generate BSS-030 Cheat Sheet LaTeX/PDF.")
    p_cs.add_argument("--course", required=True, help="Course code, e.g. CVG4181.")
    p_cs.add_argument("--input", required=True, help="Path to JSON sections file.")
    p_cs.add_argument("--mode", choices=VALID_CHEAT_SHEET_MODES, default="print_default")
    p_cs.add_argument("--output-dir", help="Directory to write .tex/.pdf files.")
    p_cs.add_argument("--accent-hex", default="#1A73E8", help="Hex accent color for section borders (default: #1A73E8).")
    p_cs.add_argument("--compile-pdf", action="store_true")
    p_cs.add_argument("--skip-lint", action="store_true")

    p_lint = sub.add_parser("lint", help="Run exam-compliance linter on a text/LaTeX file.")
    p_lint.add_argument("--input", required=True, help="Path to file to lint.")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "compile":
            src = Path(args.input).read_text(encoding="utf-8")
            manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8")) if args.manifest else None
            result = compile_study_guide(
                src,
                layout_mode=args.layout,
                slide_manifest=manifest,
                output_docx=Path(args.docx) if args.docx else None,
            )
            if args.json_out:
                Path(args.json_out).write_text(json.dumps(result, indent=2), encoding="utf-8")
            print(json.dumps({"ok": True, "title": result["title"], "omml_count": len(result["omml_blocks"]), "table_count": len(result["tables"]), "resolved_images": len(result["resolved_images"])}))
            return 0

        if args.command == "pass2-patch":
            src = Path(args.input).read_text(encoding="utf-8")
            manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8")) if args.manifest else None
            payload = build_pass2_patch_payload(src, slide_manifest=manifest, confidence_threshold=args.threshold)
            rendered = json.dumps(payload, indent=2)
            if args.output:
                Path(args.output).write_text(rendered, encoding="utf-8")
            print(rendered)
            return 0

        if args.command == "cheat-sheet":
            raw = json.loads(Path(args.input).read_text(encoding="utf-8"))
            sections = raw.get("sections") if isinstance(raw, dict) else raw
            if not isinstance(sections, list):
                raise ValueError(
                    "Cheat Sheet input JSON must be a list of sections or an object with a 'sections' list."
                )
            res = generate_cheat_sheet(
                course_code=args.course,
                sections=sections,
                mode=args.mode,
                output_dir=Path(args.output_dir) if args.output_dir else None,
                enforce_compliance=not args.skip_lint,
                compile_pdf=args.compile_pdf,
                accent_hex=args.accent_hex,
            )
            print(json.dumps({"ok": True, "mode": res["mode"], "filename": res["filename"], "tex_path": res["tex_path"], "pdf_compiled": res["pdf_compiled"]}))
            return 0

        if args.command == "lint":
            text = Path(args.input).read_text(encoding="utf-8")
            res = lint_exam_compliance(text)
            print(json.dumps(res, indent=2))
            return 0 if res["compliant"] else 2
    except (FileNotFoundError, OSError, RuntimeError, json.JSONDecodeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
