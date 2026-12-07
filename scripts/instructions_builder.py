#!/usr/bin/env python3
"""Mode-aware NotebookLM Configure Chat instruction builder (<= 9,500 chars) and drift tracker."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from strictness import (
    HARD_STOP_BANNER_L2,
    HARD_STOP_BANNER_L3,
    STRICTNESS_LABELS,
    evaluate_rubric_quotas,
    migrate_strictness_config,
)

MAX_CUSTOM_INSTRUCTIONS_CHARS = 9500
VALID_LENGTH_MODES = ("Default", "Longer", "Shorter")
INSTRUCTION_MODES = ("private_course", "public_demo_readonly")


def _clean_text(text: str) -> str:
    """Normalize newlines and strip em dashes / en dashes used as separators."""
    return (
        text.replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\u2014", "-")
        .strip()
    )


def _trim_at_paragraph_boundary(text: str, budget: int, notice: str) -> tuple[str, bool]:
    """Trim markdown section cleanly at paragraph boundaries within budget."""
    clean = _clean_text(text)
    if not clean or budget <= 0:
        return "", bool(clean)
    if len(clean) <= budget:
        return clean, False

    limit = max(0, budget - len(notice) - 2)
    if limit <= 40:
        return "", True

    paras = clean.split("\n\n")
    kept: list[str] = []
    used = 0
    for para in paras:
        sep = 2 if kept else 0
        if used + sep + len(para) <= limit:
            kept.append(para)
            used += sep + len(para)
        else:
            break

    if kept:
        return "\n\n".join(kept).rstrip() + f"\n\n{notice}", True

    snippet = clean[:limit].rsplit(" ", 1)[0].rstrip()
    if not snippet:
        return "", True
    return snippet + f"\n\n{notice}", True


def _load_json_safe(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _save_json_atomic(path: Path, data: dict[str, Any]) -> None:
    import os
    import tempfile

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent))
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


def _build_protected_core(
    course_dir: Path,
    config: dict[str, Any],
    manifest: dict[str, Any],
    *,
    mode: str,
) -> str:
    cfg = migrate_strictness_config(config)
    code = str(cfg.get("course_code") or course_dir.name)
    title = str(cfg.get("course_title") or code)
    level = cfg["strictness_level"]
    quota_info = evaluate_rubric_quotas(cfg, manifest)
    counts = quota_info["counts"]
    quotas = quota_info["quotas"]

    unlock_line = (
        "- Public Demo Unlock Rule: Because this public demo notebook is read-only, instruct the user to copy it into their own editable notebook and upload verified full-text PDFs before generating deliverables."
        if mode == "public_demo_readonly"
        else "- Private Course Unlock Rule: Instruct the user to retrieve verified full-text PDFs via Omni, Scopus, IEEE Xplore, OpenAlex OA, or ILL, save them in sources/01-Base-Papers/ or sources/02-Secondary-Sources/, ingest them, and mark them active."
    )

    lines = [
        f"Course: {code} ({title})",
        f"Instruction Mode: {mode}",
        f"Strictness Level: {level} ({STRICTNESS_LABELS[level]})",
        (
            "Active Verified Sources: "
            f"total_primary={counts['total_primary']}, "
            f"base_papers={counts['base_papers']}/{quotas['min_base_papers']}, "
            f"secondary_refereed={counts['secondary_refereed']}/{quotas['min_secondary_refereed']}, "
            f"rubric_total_target={quotas['min_total_primary']}"
        ),
        "",
        "## Mandatory Grounding and Hard-Stop Brick Protocol",
        "- Answer strictly from verified primary sources enabled in NotebookLM Sources.",
        "- Strictly exclude 03-Discovery-Reports / AI Deep Research summaries from Level 3 refereed quotas.",
        "- Never invent citations, statutory section numbers, page numbers, or unuploaded paper titles from memory.",
        f"- Under level_2_research, if required full-text primary/secondary sources are missing for a deliverable, print `{HARD_STOP_BANNER_L2}` verbatim and STOP with zero preview outlines, zero temporary drafts, and zero passive footnotes.",
        f"- Under level_3_locked, if rubric quotas are unmet, print `{HARD_STOP_BANNER_L3}` verbatim and STOP with zero preview outlines or drafts.",
        unlock_line,
        "",
        "## 3-Course Engineering Baseline (GNG5301, ITD7100, Research Skills)",
        "- Communication (GNG5301): Match the target audience without distorting facts; state Problem before Solution; declare Out-of-Scope boundaries; avoid overclaiming (quota splitting reduces drain; source locking reduces hallucination risk while requiring verification; code gates block quiz URLs without replacing course AI policies); separate verified claims, untested paths, and open risks; address Can we / Should we / How should we.",
        "- Ethics & Integrity (ITD7100): Uphold the 6 ICAI values and 8 ethical AI principles; apply the Intellectual Ownership Test (defend arguments, methods, and sources aloud without AI); confirm instructor/supervisor approval upfront; log explicit AI-use disclosures (tools, stages, limits; IEEE rules); protect confidential or human-subject IP.",
        "- Research Discipline: Follow the Wikipedia Rule (use encyclopedias or AI overviews only for topic discovery, never as primary evidence); run Scopus Boolean queries with multi-sort expanded-abstract PDF screening; apply 3-pass reading with predatory-journal checks; run the Retrieve Full-Text PDF prompt across ALL strictness levels; maintain Zotero and DOI metadata hygiene.",
    ]
    return _clean_text("\n".join(lines))


def build_custom_instructions_bundle(
    course_dir: Path,
    *,
    max_chars: int = MAX_CUSTOM_INSTRUCTIONS_CHARS,
    mode: str = "private_course",
    length_mode: str | None = None,
) -> dict[str, Any]:
    """Build deterministic Configure Chat instructions within max_chars plus hash/drift metadata."""
    if mode not in INSTRUCTION_MODES:
        raise ValueError(f"Invalid instruction mode {mode!r}. Expected one of: {INSTRUCTION_MODES}.")

    cdir = Path(course_dir)
    raw_config = _load_json_safe(cdir / "course_config.json")
    manifest = _load_json_safe(cdir / "manifest.json")
    config = migrate_strictness_config(raw_config)

    effective_length = length_mode or str(
        raw_config.get("custom_instructions_length_mode") or "Default"
    )
    if effective_length not in VALID_LENGTH_MODES:
        effective_length = "Default"

    core_text = _build_protected_core(cdir, config, manifest, mode=mode)
    if len(core_text) > max_chars:
        core_text = core_text[:max_chars].rstrip()

    parts: list[str] = [core_text]
    used = len(core_text)
    truncated_sections: list[str] = []

    # Priority 2: Active Style Card(s)
    style_blocks: list[str] = []
    style_dir = cdir / "style-guides"
    if style_dir.is_dir():
        for md_file in sorted(style_dir.glob("*.md")):
            raw_style = _clean_text(md_file.read_text(encoding="utf-8", errors="replace"))
            if raw_style:
                style_blocks.append(f"## Style Card ({md_file.name})\n{raw_style}")

    if style_blocks:
        combined_style = "\n\n".join(style_blocks)
        remaining = max_chars - used - 2
        trimmed_style, was_trimmed = _trim_at_paragraph_boundary(
            combined_style,
            remaining,
            "[Style Card trimmed at paragraph boundary to fit 9,500-char limit]",
        )
        if trimmed_style:
            parts.append(trimmed_style)
            used += 2 + len(trimmed_style)
        if was_trimmed:
            truncated_sections.append("style_card")

    # Priority 3: Per-course AGENTS.md (trimmed or omitted first when near budget)
    agents_file = cdir / "AGENTS.md"
    if agents_file.is_file():
        raw_agents = _clean_text(agents_file.read_text(encoding="utf-8", errors="replace"))
        if raw_agents:
            agents_section = f"## Course Workspace Notes\n{raw_agents}"
            remaining = max_chars - used - 2
            trimmed_agents, was_trimmed = _trim_at_paragraph_boundary(
                agents_section,
                remaining,
                "[Course AGENTS.md trimmed to fit 9,500-char limit]",
            )
            if trimmed_agents:
                parts.append(trimmed_agents)
                used += 2 + len(trimmed_agents)
            if was_trimmed:
                truncated_sections.append("agents_md")

    text = _clean_text("\n\n".join(parts))
    if len(text) > max_chars:
        text = text[:max_chars].rstrip()

    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    stored_hash = str(raw_config.get("custom_instructions_hash") or "").strip()
    synced_at = raw_config.get("custom_instructions_synced_at")
    drift_detected = bool(stored_hash != digest or not synced_at)

    return {
        "instructions": text,
        "char_count": len(text),
        "max_chars": max_chars,
        "mode": mode,
        "length_mode": effective_length,
        "hash": digest,
        "stored_hash": stored_hash,
        "synced_at": synced_at,
        "drift_detected": drift_detected,
        "truncated_sections": truncated_sections,
        "strictness_level": config["strictness_level"],
    }


def write_custom_instructions_file(
    course_dir: Path,
    *,
    max_chars: int = MAX_CUSTOM_INSTRUCTIONS_CHARS,
    mode: str = "private_course",
    length_mode: str | None = None,
    mark_synced: bool = False,
) -> dict[str, Any]:
    """Write notebooklm_custom_instructions.txt safely and persist hash/length metadata."""
    from datetime import datetime, timezone

    cdir = Path(course_dir)
    bundle = build_custom_instructions_bundle(
        cdir,
        max_chars=max_chars,
        mode=mode,
        length_mode=length_mode,
    )
    out_path = cdir / "notebooklm_custom_instructions.txt"
    out_path.write_text(bundle["instructions"] + "\n", encoding="utf-8", newline="\n")

    config_path = cdir / "course_config.json"
    manifest_path = cdir / "manifest.json"
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    if config_path.is_file():
        config = _load_json_safe(config_path)
        prev_hash = str(config.get("custom_instructions_hash") or "").strip()
        config["custom_instructions_hash"] = bundle["hash"]
        config["custom_instructions_length_mode"] = bundle["length_mode"]
        if mark_synced:
            config["custom_instructions_synced_at"] = now_iso
        elif prev_hash and prev_hash != bundle["hash"]:
            config["custom_instructions_synced_at"] = None
        else:
            config.setdefault("custom_instructions_synced_at", None)
        _save_json_atomic(config_path, config)
        bundle["synced_at"] = config.get("custom_instructions_synced_at")
        bundle["drift_detected"] = not bool(bundle["synced_at"])

    if manifest_path.is_file():
        manifest = _load_json_safe(manifest_path)
        manifest["custom_instructions_hash"] = bundle["hash"]
        manifest["custom_instructions_length_mode"] = bundle["length_mode"]
        if mark_synced:
            manifest["custom_instructions_synced_at"] = now_iso
        elif config_path.is_file():
            manifest["custom_instructions_synced_at"] = bundle.get("synced_at")
        _save_json_atomic(manifest_path, manifest)

    bundle["path"] = str(out_path)
    return bundle
