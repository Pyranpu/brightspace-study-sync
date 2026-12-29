#!/usr/bin/env python3
"""Pure stdlib index, summary, deadline, and sync report generators for course_sync."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import re
import sys
from typing import Any, Callable

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from course_sync_html import extract_pdf_outline  # noqa: E402
from course_sync_io import slugify  # noqa: E402


def generate_course_index_and_summaries(
    course_dir: Path,
    config: dict[str, Any],
    manifest: dict[str, Any],
) -> None:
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
    is_excluded_assessment: Callable[..., bool] | None = None,
) -> int:
    """Write DEADLINES.md and pure-stdlib course.ics for non-empty due dates."""
    if is_excluded_assessment is None:
        import course_sync  # noqa: PLC0415

        is_excluded_assessment = course_sync._is_excluded_assessment

    code = config.get("course_code", course_dir.name)
    entries: list[tuple[str, str, str, str]] = []
    for t in topics:
        is_assess = is_excluded_assessment(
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
