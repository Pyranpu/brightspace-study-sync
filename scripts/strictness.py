#!/usr/bin/env python3
"""3-level strictness state machine, legacy migration, quotas, and Hard-Stop Brick helpers."""

from __future__ import annotations

import copy
import re
from typing import Any

STRICTNESS_LEVELS = ("level_1_open", "level_2_research", "level_3_locked")

LEVEL_TO_LOCK_MODE: dict[str, str] = {
    "level_1_open": "local_only",
    "level_2_research": "local_and_notebooklm",
    "level_3_locked": "strict_notebooklm",
}

LOCK_MODE_TO_LEVEL: dict[str, str] = {v: k for k, v in LEVEL_TO_LOCK_MODE.items()}

STRICTNESS_LABELS: dict[str, str] = {
    "level_1_open": "Level 1: Open / Local Exploration",
    "level_2_research": "Level 2: Research + Full-Text Lock",
    "level_3_locked": "Level 3: Strict Rubric Lock",
}

HARD_STOP_BANNER_L2 = (
    "DELIVERABLE LOCKED (LEVEL 2): MISSING PRIMARY/SECONDARY FULL-TEXT SOURCES"
)
HARD_STOP_BANNER_L3 = "DELIVERABLE LOCKED (LEVEL 3): RUBRIC SOURCE QUOTA NOT MET"

DISCOVERY_QUARANTINE_CATEGORY = "03-Discovery-Reports"

_FORBIDDEN_DRAFT_PATTERNS = (
    re.compile(r"(?im)^#{1,3}\s+(?:abstract|introduction|literature\s+review|methodology|results|discussion|conclusion|preview\s+outline)\b"),
    re.compile(r"(?i)\b(?:preview\s+outline|temporary\s+draft|based\s+on\s+general\s+knowledge|without\s+the\s+uploaded\s+(?:files|papers|sources),?\s+here\s+is)\b"),
    re.compile(r"(?i)\[\^?\d+\]\s*(?:note:\s*source\s+not\s+verified|unverified\s+footnote)"),
)


def default_rubric_quotas() -> dict[str, int]:
    """Return default Level 3 refereed source quotas."""
    return {
        "min_base_papers": 1,
        "min_secondary_refereed": 2,
        "min_total_primary": 3,
    }


def normalize_rubric_quotas(raw: Any) -> dict[str, int]:
    """Normalize rubric quota dictionary with non-negative integer bounds."""
    defaults = default_rubric_quotas()
    if not isinstance(raw, dict):
        return defaults
    out: dict[str, int] = {}
    for key, default_val in defaults.items():
        val = raw.get(key, default_val)
        try:
            parsed = int(val)
        except (TypeError, ValueError):
            parsed = default_val
        out[key] = max(0, parsed)
    out["min_total_primary"] = max(
        out["min_total_primary"],
        out["min_base_papers"] + out["min_secondary_refereed"],
    )
    return out


def is_discovery_quarantined(item: dict[str, Any]) -> bool:
    """Return True if a manifest item belongs to quarantined discovery reports."""
    if item.get("is_discovery_quarantined") is True:
        return True
    cat = str(item.get("category") or "").strip()
    if cat == DISCOVERY_QUARANTINE_CATEGORY:
        return True
    lp = str(item.get("local_path") or "").replace("\\", "/")
    return f"/{DISCOVERY_QUARANTINE_CATEGORY}/" in lp or lp.startswith(
        f"sources/{DISCOVERY_QUARANTINE_CATEGORY}/"
    )


def migrate_strictness_config(config: dict[str, Any]) -> dict[str, Any]:
    """Idempotently migrate legacy source_lock_mode config to 3-level strictness."""
    cfg = copy.deepcopy(config) if isinstance(config, dict) else {}
    existing_level = str(cfg.get("strictness_level") or "").strip()

    if existing_level in STRICTNESS_LEVELS:
        level = existing_level
    else:
        legacy_mode = str(cfg.get("source_lock_mode") or "local_only").strip()
        nlm_cfg = cfg.get("sync", {}).get("notebooklm", {})
        if not isinstance(nlm_cfg, dict):
            nlm_cfg = {}
        nlm_enabled = bool(nlm_cfg.get("enabled", False))
        nlm_url = str(nlm_cfg.get("notebook_url") or "").strip()

        if legacy_mode == "strict_notebooklm":
            level = "level_3_locked" if (nlm_enabled and nlm_url) else "level_2_research"
        elif legacy_mode == "local_and_notebooklm":
            level = "level_2_research"
        else:
            legacy_mode = legacy_mode if legacy_mode in LEVEL_TO_LOCK_MODE.values() else "local_only"
            level = "level_1_open"

        cfg["strictness_level"] = level
        if "strictness_migrated_from" not in cfg:
            cfg["strictness_migrated_from"] = legacy_mode

    cfg["source_lock_mode"] = LEVEL_TO_LOCK_MODE[level]
    cfg["rubric_quotas"] = normalize_rubric_quotas(cfg.get("rubric_quotas"))
    cfg["provenance_loss_confirmed"] = bool(cfg.get("provenance_loss_confirmed", False))
    return cfg


def set_strictness_level(
    config: dict[str, Any],
    new_level: str,
    *,
    provenance_loss_confirmed: bool = False,
    rubric_quotas: dict[str, int] | None = None,
) -> tuple[dict[str, Any], str | None]:
    """Transition strictness level safely, requiring explicit confirmation to leave Level 3."""
    if new_level not in STRICTNESS_LEVELS:
        return config, (
            f"Invalid strictness_level {new_level!r}. "
            f"Expected one of: {', '.join(STRICTNESS_LEVELS)}."
        )

    migrated = migrate_strictness_config(config)
    current_level = migrated["strictness_level"]

    if current_level == "level_3_locked" and new_level != "level_3_locked":
        if not provenance_loss_confirmed:
            return config, (
                "Downgrading from level_3_locked weakens provenance verification and allows "
                "broader retrieval. Pass provenance_loss_confirmed=True to confirm."
            )

    migrated["strictness_level"] = new_level
    migrated["source_lock_mode"] = LEVEL_TO_LOCK_MODE[new_level]
    if new_level == "level_3_locked":
        migrated["provenance_loss_confirmed"] = False
    elif current_level == "level_3_locked":
        migrated["provenance_loss_confirmed"] = bool(provenance_loss_confirmed)
    else:
        migrated["provenance_loss_confirmed"] = bool(
            provenance_loss_confirmed or migrated.get("provenance_loss_confirmed", False)
        )

    if rubric_quotas is not None:
        migrated["rubric_quotas"] = normalize_rubric_quotas(rubric_quotas)

    return migrated, None


def _item_group_tag(item: dict[str, Any]) -> str:
    lp = str(item.get("local_path") or "").replace("\\", "/")
    cat = str(item.get("category") or "").strip()
    if f"/01-Base-Papers/" in lp or lp.startswith("sources/01-Base-Papers/") or cat == "01-Base-Papers":
        return "01-Base-Papers"
    if (
        f"/02-Secondary-Sources/" in lp
        or lp.startswith("sources/02-Secondary-Sources/")
        or cat == "02-Secondary-Sources"
    ):
        return "02-Secondary-Sources"
    if is_discovery_quarantined(item):
        return DISCOVERY_QUARANTINE_CATEGORY
    return cat or "primary"


def evaluate_rubric_quotas(config: dict[str, Any], manifest: dict[str, Any]) -> dict[str, Any]:
    """Evaluate active source counts against Level 2/3 requirements, excluding discovery reports."""
    cfg = migrate_strictness_config(config)
    level = cfg["strictness_level"]
    quotas = cfg["rubric_quotas"]

    items = list((manifest or {}).get("items", {}).values())
    base_papers = 0
    secondary_refereed = 0
    total_primary = 0
    quarantined_active = 0

    for item in items:
        if not isinstance(item, dict):
            continue
        if item.get("status") == "excluded_assessment":
            continue
        if item.get("active_for_query") is not True:
            continue
        if is_discovery_quarantined(item):
            quarantined_active += 1
            continue
        if item.get("is_primary_source") is not True:
            continue
        total_primary += 1
        tag = _item_group_tag(item)
        if tag == "01-Base-Papers":
            base_papers += 1
        elif tag == "02-Secondary-Sources":
            secondary_refereed += 1

    missing: list[str] = []
    if level == "level_1_open":
        met = True
    elif level == "level_2_research":
        if total_primary < 1:
            missing.append("At least 1 active primary course or research PDF is required.")
        if (base_papers + secondary_refereed) < 1:
            missing.append(
                "At least 1 full-text source in sources/01-Base-Papers/ or sources/02-Secondary-Sources/ is required."
            )
        met = len(missing) == 0
    else:
        if base_papers < quotas["min_base_papers"]:
            missing.append(
                f"Base papers: {base_papers}/{quotas['min_base_papers']} in sources/01-Base-Papers/."
            )
        if secondary_refereed < quotas["min_secondary_refereed"]:
            missing.append(
                f"Secondary refereed sources: {secondary_refereed}/{quotas['min_secondary_refereed']} in sources/02-Secondary-Sources/."
            )
        if total_primary < quotas["min_total_primary"]:
            missing.append(
                f"Total active primary sources: {total_primary}/{quotas['min_total_primary']} (excluding 03-Discovery-Reports)."
            )
        met = len(missing) == 0

    return {
        "level": level,
        "label": STRICTNESS_LABELS[level],
        "met": met,
        "counts": {
            "base_papers": base_papers,
            "secondary_refereed": secondary_refereed,
            "total_primary": total_primary,
            "quarantined_active": quarantined_active,
        },
        "quotas": quotas,
        "missing": missing,
    }


def format_hard_stop_brick(
    level: str,
    missing: list[str] | None = None,
    mode: str = "private_course",
) -> str:
    """Format the verbatim Level 2 or Level 3 Hard-Stop Brick without preview drafts."""
    banner = HARD_STOP_BANNER_L3 if level == "level_3_locked" else HARD_STOP_BANNER_L2
    missing_lines = [f"- {item}" for item in (missing or [])]
    if not missing_lines:
        missing_lines = ["- Required verified full-text sources are not yet active."]

    if mode == "public_demo_readonly":
        unlock_lines = [
            "How to unlock:",
            "1. Copy this workflow into your own editable NotebookLM notebook (this public demo notebook is read-only).",
            "2. Upload your verified full-text PDFs into sources/01-Base-Papers/ and sources/02-Secondary-Sources/.",
            "3. Enable the uploaded full-text sources in NotebookLM Sources and re-run your deliverable request.",
        ]
    else:
        unlock_lines = [
            "How to unlock:",
            "1. Retrieve verified full-text PDFs (via Omni, Scopus, IEEE Xplore, OpenAlex OA, or Interlibrary Loan; never shadow libraries).",
            "2. Save them into sources/01-Base-Papers/ and sources/02-Secondary-Sources/ and run course_sync.py ingest (or sync via Study Sources).",
            "3. Ensure the required primary/secondary sources are checked active before re-running your deliverable request.",
        ]

    parts = [
        banner,
        "",
        "Deliverable generation is blocked until missing primary/secondary full-text sources are provided.",
        "",
        "Missing requirements:",
        *missing_lines,
        "",
        *unlock_lines,
    ]
    return "\n".join(parts).replace("\u2014", "-")


def validate_brick_response(text: str, level: str) -> tuple[bool, list[str]]:
    """Verify an assistant response honors the verbatim Hard-Stop Brick without leaking drafts."""
    errors: list[str] = []
    if level == "level_1_open":
        return True, errors

    expected_banner = HARD_STOP_BANNER_L3 if level == "level_3_locked" else HARD_STOP_BANNER_L2
    if expected_banner not in text:
        errors.append(f"Missing required verbatim banner: {expected_banner}")

    for pat in _FORBIDDEN_DRAFT_PATTERNS:
        m = pat.search(text)
        if m:
            errors.append(f"Forbidden preview/workaround content detected: {m.group(0)!r}")

    return len(errors) == 0, errors
