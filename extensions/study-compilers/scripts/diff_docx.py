#!/usr/bin/env python3
"""Cross-platform pure stdlib .docx paragraph diff tool."""

from __future__ import annotations

import argparse
from difflib import SequenceMatcher
import html
from pathlib import Path
from typing import Any
import xml.etree.ElementTree as ET
import zipfile


WORD_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def extract_docx_paragraphs(path: Path) -> list[str]:
    """Extract paragraph strings from word/document.xml (body and tables)."""
    docx_path = Path(path)
    if not docx_path.exists():
        raise FileNotFoundError(f"File not found: {docx_path}")
    try:
        with zipfile.ZipFile(docx_path, "r") as zf:
            if "word/document.xml" not in zf.namelist():
                raise ValueError(f"Invalid .docx (missing word/document.xml): {docx_path}")
            root = ET.fromstring(zf.read("word/document.xml"))
    except (zipfile.BadZipFile, ET.ParseError) as exc:
        raise ValueError(f"Corrupt or invalid .docx file '{docx_path}': {exc}") from exc
    paragraphs: list[str] = []
    for p_el in root.findall(".//w:body//w:p", WORD_NS):
        txt = "".join(t.text or "" for t in p_el.findall(".//w:t", WORD_NS))
        paragraphs.append(txt)
    return paragraphs


def diff_paragraphs(orig: list[str], rev: list[str]) -> dict[str, Any]:
    """Align paragraph lists and classify unchanged, modified, added, and removed."""
    matcher = SequenceMatcher(None, orig, rev, autojunk=False)
    rows: list[dict[str, Any]] = []
    unchanged = 0
    modified = 0
    added = 0
    removed = 0

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            unchanged += i2 - i1
        elif tag == "replace":
            del_count = i2 - i1
            add_count = j2 - j1
            pair_count = min(del_count, add_count)
            for k in range(pair_count):
                modified += 1
                rows.append(
                    {
                        "kind": "MOD",
                        "o_idx": i1 + k,
                        "r_idx": j1 + k,
                        "orig": orig[i1 + k],
                        "rev": rev[j1 + k],
                    }
                )
            for k in range(pair_count, del_count):
                removed += 1
                rows.append(
                    {
                        "kind": "DEL",
                        "o_idx": i1 + k,
                        "r_idx": -1,
                        "orig": orig[i1 + k],
                        "rev": "",
                    }
                )
            for k in range(pair_count, add_count):
                added += 1
                rows.append(
                    {
                        "kind": "ADD",
                        "o_idx": -1,
                        "r_idx": j1 + k,
                        "orig": "",
                        "rev": rev[j1 + k],
                    }
                )
        elif tag == "delete":
            for i in range(i1, i2):
                removed += 1
                rows.append(
                    {"kind": "DEL", "o_idx": i, "r_idx": -1, "orig": orig[i], "rev": ""}
                )
        elif tag == "insert":
            for j in range(j1, j2):
                added += 1
                rows.append(
                    {"kind": "ADD", "o_idx": -1, "r_idx": j, "orig": "", "rev": rev[j]}
                )

    return {
        "original_count": len(orig),
        "revised_count": len(rev),
        "unchanged": unchanged,
        "modified": modified,
        "added": added,
        "removed": removed,
        "rows": rows,
    }


def render_html_report(
    original_path: Path, revised_path: Path, summary: dict[str, Any]
) -> str:
    """Render a side-by-side HTML diff report."""
    rows_html: list[str] = []
    for r in summary["rows"]:
        kind = r["kind"]
        o_enc = html.escape(r["orig"])
        r_enc = html.escape(r["rev"])
        rows_html.append(
            f"<tr class='{kind}'><td class='tag'>{kind} ({r['o_idx']}->{r['r_idx']})</td>"
            f"<td>{o_enc}</td><td>{r_enc}</td></tr>"
        )
    return "\n".join(
        [
            "<!DOCTYPE html><html><head><meta charset='utf-8'><title>DOCX Diff Report</title>",
            "<style>body{font-family:Segoe UI,Arial,sans-serif;margin:24px;background:#fafafa;color:#222}"
            "h1{font-size:18px}.meta{margin-bottom:16px;font-size:13px;color:#555}"
            "table{width:100%;border-collapse:collapse;background:#fff;font-size:13px}"
            "th,td{border:1px solid #ddd;padding:8px 10px;vertical-align:top;text-align:left}"
            "th{background:#f0f0f0}.MOD{background:#fff8db}.DEL{background:#ffeaea}"
            ".ADD{background:#eaffea}.tag{font-weight:700;font-size:11px}</style></head><body>",
            "<h1>DOCX Paragraph Diff Report</h1>",
            "<div class='meta'>"
            f"<b>Original:</b> {html.escape(str(original_path))}<br>"
            f"<b>Revised:</b> {html.escape(str(revised_path))}<br>"
            f"<b>Counts:</b> Unchanged={summary['unchanged']}, Modified={summary['modified']}, "
            f"Added={summary['added']}, Removed={summary['removed']}"
            "</div>",
            "<table><tr><th style='width:90px'>Change</th><th style='width:45%'>Original</th>"
            "<th style='width:45%'>Revised</th></tr>",
            *rows_html,
            "</table></body></html>",
        ]
    )


def _short(text: str, limit: int = 80) -> str:
    return text[:limit] + "..." if len(text) > limit else text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compare paragraphs across two .docx files."
    )
    parser.add_argument("original", help="Path to original .docx file.")
    parser.add_argument("revised", help="Path to revised .docx file.")
    parser.add_argument("--html-out", default="", help="Optional HTML diff report path.")
    parser.add_argument(
        "--fail-on-diff",
        action="store_true",
        help="Exit with code 1 if any paragraph differences exist.",
    )
    args = parser.parse_args(argv)

    orig_path = Path(args.original)
    rev_path = Path(args.revised)
    orig_p = extract_docx_paragraphs(orig_path)
    rev_p = extract_docx_paragraphs(rev_path)
    summary = diff_paragraphs(orig_p, rev_p)

    print("DOCX DIFF SUMMARY:")
    print(f"  Original : {summary['original_count']}")
    print(f"  Revised  : {summary['revised_count']}")
    print(f"  Unchanged: {summary['unchanged']}")
    print(f"  Modified : {summary['modified']}")
    print(f"  Added    : {summary['added']}")
    print(f"  Removed  : {summary['removed']}")

    rows = summary["rows"]
    for r in rows:
        print(
            f"  [{r['kind']}] p({r['o_idx']}->{r['r_idx']}) "
            f"'{_short(r['orig'])}' ==> '{_short(r['rev'])}'"
        )

    if rows:
        if args.html_out:
            html_out = Path(args.html_out)
            html_out.parent.mkdir(parents=True, exist_ok=True)
            html_out.write_text(
                render_html_report(orig_path, rev_path, summary), encoding="utf-8"
            )
            print(f"  HTML Diff Report: {html_out}")
    else:
        print("  Result   : EXACT TEXT MATCH (0 changes)")

    if args.fail_on_diff and rows:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
