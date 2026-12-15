#!/usr/bin/env python3
"""Mode-aware NotebookLM Configure Chat instruction builder (<= 9,500 chars) and drift tracker."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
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
    """Normalize newlines and strip em dashes and en dashes."""
    return (
        text.replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\u2014", "-")
        .replace("\u2013", "-")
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


def _as_str_list(value: Any) -> list[str]:
    """Normalize a string or sequence of strings into a clean list."""
    if isinstance(value, str):
        cleaned = _clean_text(value)
        return [cleaned] if cleaned else []
    if isinstance(value, (list, tuple)):
        items: list[str] = []
        for entry in value:
            cleaned = _clean_text(str(entry))
            if cleaned:
                items.append(cleaned)
        return items
    return []


def _resolve_block_a_layer(config: dict[str, Any], *, mode: str = "private_course") -> str:
    cfg = migrate_strictness_config(config)
    level = cfg["strictness_level"]
    return f"{level} ({STRICTNESS_LABELS[level]}) [{mode}]"


def _resolve_block_b_layer(config: dict[str, Any]) -> str:
    profile = (config or {}).get("study_profile")
    if isinstance(profile, dict):
        name = _clean_text(str(profile.get("name") or ""))
        discipline = _clean_text(str(profile.get("discipline") or ""))
        if name and discipline:
            return f"{name} ({discipline})"
        if name or discipline:
            return name or discipline
        return "custom_profile"
    if isinstance(profile, str) and _clean_text(profile):
        return "custom_inline"
    if isinstance(profile, list) and _as_str_list(profile):
        return f"custom_rules ({len(_as_str_list(profile))})"
    return "default_academic"


def build_block_a(
    course_dir: Path,
    config: dict[str, Any],
    manifest: dict[str, Any],
    *,
    mode: str = "private_course",
) -> str:
    """Build Block A: Level 1/2/3 integrity locks, Hard-Stop Brick protocol, and source quotas."""
    if mode not in INSTRUCTION_MODES:
        raise ValueError(f"Invalid instruction mode {mode!r}. Expected one of: {INSTRUCTION_MODES}.")

    cfg = migrate_strictness_config(config)
    code = str(cfg.get("course_code") or Path(course_dir).name)
    title = str(cfg.get("course_title") or code)
    level = cfg["strictness_level"]
    quota_info = evaluate_rubric_quotas(cfg, manifest or {})
    counts = quota_info["counts"]
    quotas = quota_info["quotas"]

    unlock_line = (
        "- Public Demo Unlock Rule: Because this public demo notebook is read-only, instruct the user to copy it into their own editable notebook and upload verified full-text PDFs before generating deliverables."
        if mode == "public_demo_readonly"
        else "- Private Course Unlock Rule: Instruct the user to retrieve verified full-text PDFs via Omni, Scopus, IEEE Xplore, OpenAlex OA, or ILL, save them in sources/01-Base-Papers/ or sources/02-Secondary-Sources/, ingest them, and mark them active."
    )

    lines = [
        "## Block A: Integrity Locks and Hard-Stop Protocol",
        f"Course: {code} ({title})",
        f"Instruction Mode: {mode}",
        f"Active Strictness Level: {level} ({STRICTNESS_LABELS[level]})",
        (
            "Active Verified Sources: "
            f"total_primary={counts['total_primary']}, "
            f"base_papers={counts['base_papers']}/{quotas['min_base_papers']}, "
            f"secondary_refereed={counts['secondary_refereed']}/{quotas['min_secondary_refereed']}, "
            f"rubric_total_target={quotas['min_total_primary']}, "
            f"quarantined_discovery={counts['quarantined_active']}"
        ),
        "",
        "### Level 1/2/3 Integrity Locks",
        "- level_1_open (Open / Local Exploration): Ground answers in enabled local course sources and explicitly flag any gap not covered by uploaded files.",
        "- level_2_research (Research + Full-Text Lock): Require at least 1 active primary course/research PDF in sources/01-Base-Papers/ or sources/02-Secondary-Sources/ before drafting deliverables.",
        "- level_3_locked (Strict Rubric Lock): Enforce all rubric source quotas (base papers, secondary refereed sources, and total primary sources) and exclude 03-Discovery-Reports from refereed counts.",
        "",
        "### Mandatory Grounding and Hard-Stop Brick Protocol",
        "- Answer strictly from verified primary sources enabled in NotebookLM Sources.",
        "- Strictly exclude 03-Discovery-Reports / AI Deep Research summaries from Level 3 refereed quotas.",
        "- Never invent citations, statutory section numbers, page numbers, or unuploaded paper titles from memory.",
        f"- Under level_2_research, if required full-text primary/secondary sources are missing for a deliverable, print `{HARD_STOP_BANNER_L2}` verbatim and STOP with zero preview outlines, zero temporary drafts, and zero passive footnotes.",
        f"- Under level_3_locked, if rubric quotas are unmet, print `{HARD_STOP_BANNER_L3}` verbatim and STOP with zero preview outlines or drafts.",
        unlock_line,
        "",
        "### 3-Course Engineering Baseline (ELG/GNG5301, GNG5301, ITD7100, Research Skills)",
        "- Communication (ELG/GNG5301 and GNG5301): Match the target audience without distorting facts; state Problem before Solution; declare Out-of-Scope boundaries; avoid overclaiming (quota splitting reduces drain; source locking reduces hallucination risk while requiring verification; code gates block quiz URLs without replacing course AI policies); separate verified claims, untested paths, and open risks; address Can we / Should we / How should we.",
        "- Ethics & Integrity (ITD7100): Uphold the 6 ICAI values and 8 ethical AI principles; apply the Intellectual Ownership Test (defend arguments, methods, and sources aloud without AI); confirm instructor/supervisor approval upfront; log explicit AI-use disclosures (tools, stages, limits; IEEE rules); protect confidential or human-subject IP.",
        "- Research Discipline: Follow the Wikipedia Rule (use encyclopedias or AI overviews only for topic discovery, never as primary evidence); run Scopus Boolean queries with multi-sort expanded-abstract PDF screening; apply 3-pass reading with predatory-journal checks; run the Retrieve Full-Text PDF prompt across ALL strictness levels; maintain Zotero and DOI metadata hygiene.",
    ]
    return _clean_text("\n".join(lines))


def build_block_b(config: dict[str, Any] | None) -> str:
    """Build Block B: Course study_profile pedagogy rules with clean defaults."""
    cfg = config if isinstance(config, dict) else {}
    raw_profile = cfg.get("study_profile")

    default_name = "Default Academic Study Profile"
    default_discipline = _clean_text(str(cfg.get("discipline") or "Course-Grounded Academic Study"))
    default_pedagogy = [
        "Use active-recall checkpoints and step-by-step explanations grounded strictly in enabled course sources.",
        "State governing assumptions, units, and boundary conditions before quoting derived results.",
    ]
    default_assessment = "Concept mastery, worked problem solving, and exam-ready synthesis without fabricated citations."
    default_response_style = "Concise, structured, mechanism-first explanations with explicit source-gap callouts."
    extra_rules: list[str] = []

    name = default_name
    discipline = default_discipline
    pedagogy_rules = list(default_pedagogy)
    assessment_focus = default_assessment
    response_style = default_response_style

    if isinstance(raw_profile, dict):
        name = _clean_text(str(raw_profile.get("name") or "")) or default_name
        discipline = _clean_text(str(raw_profile.get("discipline") or "")) or default_discipline
        parsed_pedagogy = _as_str_list(raw_profile.get("pedagogy_rules"))
        if parsed_pedagogy:
            pedagogy_rules = parsed_pedagogy
        parsed_assessment = _as_str_list(raw_profile.get("assessment_focus"))
        if parsed_assessment:
            assessment_focus = "; ".join(parsed_assessment)
        parsed_style = _as_str_list(raw_profile.get("response_style"))
        if parsed_style:
            response_style = "; ".join(parsed_style)
        extra_rules = _as_str_list(raw_profile.get("custom_rules"))
    elif isinstance(raw_profile, str):
        cleaned = _clean_text(raw_profile)
        if cleaned:
            extra_rules = [cleaned]
    elif isinstance(raw_profile, list):
        parsed_list = _as_str_list(raw_profile)
        if parsed_list:
            pedagogy_rules = parsed_list

    lines = [
        "## Block B: Course Study Profile and Pedagogy Rules",
        f"Study Profile: {name}",
        f"Discipline: {discipline}",
        f"Assessment Focus: {assessment_focus}",
        f"Response Style: {response_style}",
        "",
        "### Pedagogy Rules",
        *[f"- {rule}" for rule in pedagogy_rules],
    ]
    if extra_rules:
        lines.append("")
        lines.append("### Custom Profile Rules")
        lines.extend(f"- {rule}" for rule in extra_rules)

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

    block_a_layer = _resolve_block_a_layer(config, mode=mode)
    block_b_layer = _resolve_block_b_layer(raw_config)

    # Priority 1: Block A (Protected Integrity Locks and Hard-Stop Protocol)
    block_a_text = build_block_a(cdir, config, manifest, mode=mode)
    truncated_sections: list[str] = []
    if len(block_a_text) > max_chars:
        block_a_text = block_a_text[:max_chars].rstrip()
        truncated_sections.append("block_a")

    parts: list[str] = [block_a_text]
    used = len(block_a_text)

    # Priority 2: Block B (Course Study Profile / Pedagogy Rules)
    block_b_text = build_block_b(raw_config)
    if block_b_text:
        remaining = max_chars - used - 2
        trimmed_b, was_trimmed = _trim_at_paragraph_boundary(
            block_b_text,
            remaining,
            "[Block B Study Profile trimmed at paragraph boundary to fit 9,500-char limit]",
        )
        if trimmed_b:
            parts.append(trimmed_b)
            used += 2 + len(trimmed_b)
        if was_trimmed:
            truncated_sections.append("block_b")

    # Priority 3: Active Style Card(s)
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

    # Priority 4: Per-course AGENTS.md (trimmed or omitted first when near budget)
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
    short_hash = digest[:8]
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
        "short_hash": short_hash,
        "block_a_layer": block_a_layer,
        "block_b_layer": block_b_layer,
        "stored_hash": stored_hash,
        "synced_at": synced_at,
        "drift_detected": drift_detected,
        "truncated_sections": truncated_sections,
        "strictness_level": config["strictness_level"],
    }


def build_notebook_summary(
    course_config: dict[str, Any],
    instruction_hash: str,
    manifest: dict[str, Any] | None = None,
    *,
    chat_state: str | None = None,
    refreshed_at: str | None = None,
) -> str:
    """Build NotebookLM Custom Notebook Summary with welcome quick-start and live verification stamp."""
    raw_cfg = course_config if isinstance(course_config, dict) else {}
    cfg = migrate_strictness_config(raw_cfg)
    level = cfg["strictness_level"]
    mode = str(raw_cfg.get("instruction_mode") or "private_course")
    if mode not in INSTRUCTION_MODES:
        mode = "private_course"

    code = _clean_text(str(raw_cfg.get("course_code") or "COURSE"))
    title = _clean_text(str(raw_cfg.get("course_title") or code))
    quota_info = evaluate_rubric_quotas(cfg, manifest or {})
    counts = quota_info["counts"]

    full_hash = _clean_text(str(instruction_hash or ""))
    short_hash = full_hash[:8] if full_hash else "00000000"

    stored_hash = str(raw_cfg.get("custom_instructions_hash") or "").strip()
    synced_at = raw_cfg.get("custom_instructions_synced_at")

    if chat_state is None:
        is_clean = bool(synced_at) and (not stored_hash or stored_hash == full_hash or stored_hash[:8] == short_hash)
        resolved_chat_state = "Synced & Clean" if is_clean else "Clear Stale Chat Needed"
    else:
        normalized_state = _clean_text(str(chat_state)).lower()
        if normalized_state in ("synced & clean", "synced", "clean"):
            resolved_chat_state = "Synced & Clean"
        elif normalized_state in ("clear stale chat needed", "stale", "dirty", "drift"):
            resolved_chat_state = "Clear Stale Chat Needed"
        else:
            resolved_chat_state = _clean_text(str(chat_state))

    timestamp = _clean_text(str(refreshed_at or "")) or (
        _clean_text(str(synced_at))
        if synced_at
        else datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    )

    block_a_layer = _resolve_block_a_layer(cfg, mode=mode)
    block_b_layer = _resolve_block_b_layer(raw_cfg)

    lines = [
        f"## {code} ({title}) - Brightspace Study Sync",
        "Welcome! This notebook is managed by Brightspace Study Sync for source-grounded study and research.",
        "1. Scope source checkboxes: Enable only the primary and secondary sources relevant to your current question.",
        "2. Clear stale chat after syncs: Clear NotebookLM chat history whenever sources or Configure Chat instructions change.",
        "3. Chat vs. Studio split: Use Chat for source-grounded Q&A and citations; use Studio for study guides, audio, and flashcards.",
        "",
        "### Live Verification Stamp",
        f"- Lock Stage: {level} ({STRICTNESS_LABELS[level]})",
        f"- Block A Layer: {block_a_layer}",
        f"- Block B Layer: {block_b_layer}",
        (
            "- Active Sources: "
            f"Primary: {counts['total_primary']} | "
            f"Secondary: {counts['secondary_refereed']} | "
            f"Quarantined Discovery: {counts['quarantined_active']}"
        ),
        f"- Chat State: {resolved_chat_state}",
        f"- Last Refresh (UTC): {timestamp}",
        f"- Config Hash (SHA-256): {short_hash}",
    ]
    return _clean_text("\n".join(lines))


def write_custom_instructions_file(
    course_dir: Path,
    *,
    max_chars: int = MAX_CUSTOM_INSTRUCTIONS_CHARS,
    mode: str = "private_course",
    length_mode: str | None = None,
    mark_synced: bool = False,
) -> dict[str, Any]:
    """Write notebooklm_custom_instructions.txt safely and persist hash/length metadata."""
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
