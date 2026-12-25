#!/usr/bin/env python3
"""Python 3.10+ stdlib Dev Pipeline Sync CLI for courses and projects."""

from __future__ import annotations

import argparse
from collections.abc import Callable
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any


def _find_bss_repo_root(start: Path) -> Path | None:
    """Walk upward from start (or BSS_REPO_ROOT) to locate the BSS repo root."""
    env_root = os.environ.get("BSS_REPO_ROOT", "").strip()
    if env_root:
        cand = Path(env_root).expanduser().resolve()
        if (cand / "scripts" / "course_sync.py").is_file():
            return cand
    for parent in (start, *start.parents):
        if (parent / "plugin.json").is_file() and (parent / "scripts" / "course_sync.py").is_file():
            return parent
    return None


SCRIPTS_DIR = Path(__file__).resolve().parent
_BSS_REPO_ROOT = _find_bss_repo_root(SCRIPTS_DIR)
_CORE_SCRIPTS_DIR = (_BSS_REPO_ROOT / "scripts") if _BSS_REPO_ROOT is not None else None
if _CORE_SCRIPTS_DIR is not None and str(_CORE_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_CORE_SCRIPTS_DIR))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
elif sys.path[0] != str(SCRIPTS_DIR):
    sys.path.remove(str(SCRIPTS_DIR))
    sys.path.insert(0, str(SCRIPTS_DIR))

try:
    from course_sync import (  # noqa: E402
        save_json_atomic,
        utc_now_iso,
    )
except ImportError as exc:
    raise ImportError(
        "course_sync.py not found. Set BSS_REPO_ROOT to your brightspace-study-sync checkout."
    ) from exc

GEMINI_STATE_REL_PATH = Path(".brightspace-sync") / "gemini_state.json"
PIPELINE_STATE_REL_PATH = Path(".sync_staging") / "pipeline_state.json"
LEGACY_TXT_REL_PATH = Path(".sync_staging") / "last_pipeline_rev.txt"
LEGACY_JSON_REL_PATH = Path(".sync_staging") / "last_style_pipeline_rev.json"
PAYLOAD_REL_PATH = Path(".sync_staging") / "drive_sync_payload.md"
HANDOFF_REL_PATH = Path(".sync_staging") / "handoff.md"
RESPONSE_REL_PATH = Path(".sync_staging") / "response.md"
LEDGER_REL_PATH = Path(".sync_staging") / "session_ledger.md"

_SPEC_REV_RE = re.compile(r"(?im)^\s*(?:[-*#>]+\s*)?Spec\s+Rev(?:\s*[:=]\s*|\s+)([A-Za-z0-9._-]+)")
_MOD_REV_RE = re.compile(r"(?m)\b(MOD-\d{2,3})\s*[:=]\s*([A-Za-z0-9._-]+)")
_PART_B_HEADER_RE = re.compile(r"(?im)^\s*(?:#{1,6}\s+PART\s+B\b|PART\s+B\s*(?:[:\-]|$))")
_PART_B_INVARIANT_RE = re.compile(r"(?i)\bpart\s+b\s+(?:invariant|change|update|modified)\b")
_RETRYABLE_ERR_RE = re.compile(
    r"(?i)(?:\b403\b|\b429\b|rate\s*limit|quota|SEC_E_UNTRUSTED_ROOT|schannel|SSL|timed?\s*out|temporarily\s+unavailable)"
)
_OUTER_FENCE_RE = re.compile(r"^\s*```[A-Za-z0-9_-]*\s*\r?\n([\s\S]*?)\r?\n```\s*$")
_WRAPPED_TRIGGER_RE = re.compile(
    r"(?:`|\x22|')([/@][A-Za-z0-9][A-Za-z0-9_:-]*)(?:`|\x22|')"
)


class WorkspaceBoundaryError(PermissionError):
    """Raised when a target workspace sits outside the active workspace root."""


def _sanitize_no_dashes(text: str) -> str:
    """Replace em/en dashes with plain ASCII punctuation."""
    return str(text or "").replace("\u2014", ", ").replace("\u2013", "-")


def check_workspace_boundary(
    target_dir: Path,
    active_root: Path | None = None,
    allow_outside: bool = False,
) -> Path:
    """Ensure target_dir is inside active_root unless allow_outside is True."""
    resolved_target = Path(target_dir).expanduser().resolve()
    if allow_outside:
        return resolved_target
    resolved_active = (
        Path(active_root).expanduser().resolve()
        if active_root is not None
        else Path.cwd().resolve()
    )
    if resolved_target == resolved_active or resolved_target.is_relative_to(resolved_active):
        return resolved_target
    raise WorkspaceBoundaryError(
        f"Cross-workspace write blocked: target '{resolved_target}' is outside "
        f"active workspace '{resolved_active}'. Switch your active workspace to "
        f"'{resolved_target}' or pass --allow-outside-workspace."
    )


def detect_workspace_kind(workspace_dir: Path) -> str:
    """Return 'course' when course_config.json exists, otherwise 'project'."""
    wdir = Path(workspace_dir).expanduser()
    return "course" if (wdir / "course_config.json").is_file() else "project"


def _normalize_binding(raw: Any, default_type: str) -> dict[str, str]:
    data = raw if isinstance(raw, dict) else {}
    return {
        "dev_pipeline_doc_id": str(data.get("dev_pipeline_doc_id") or "").strip(),
        "build_tracker_sheet_id": str(data.get("build_tracker_sheet_id") or "").strip(),
        "project_type": str(data.get("project_type") or default_type).strip() or default_type,
    }


def _read_json_dict(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
        return loaded if isinstance(loaded, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def load_pipeline_binding(workspace_dir: Path) -> dict[str, Any]:
    """Load persistent pipeline bindings from course_config.json, gemini_state.json, or .sync_staging/pipeline_binding.json."""
    wdir = Path(workspace_dir).expanduser()
    kind = detect_workspace_kind(wdir)
    staging_binding_path = wdir / ".sync_staging" / "pipeline_binding.json"
    if kind == "course":
        cfg_path = wdir / "course_config.json"
        config = _read_json_dict(cfg_path)
        sync_cfg = config.get("sync", {})
        raw_pipe = sync_cfg.get("pipeline") if isinstance(sync_cfg, dict) else None
        binding = _normalize_binding(raw_pipe, "course")
        source_file = str(cfg_path)
        if not binding["dev_pipeline_doc_id"] and not binding["build_tracker_sheet_id"]:
            staging_raw = _read_json_dict(staging_binding_path)
            if staging_raw:
                binding = _normalize_binding(staging_raw, "course")
                source_file = str(staging_binding_path)
            else:
                state_raw = _read_json_dict(wdir / GEMINI_STATE_REL_PATH)
                if isinstance(state_raw.get("pipeline"), dict):
                    binding = _normalize_binding(state_raw.get("pipeline"), "course")
                    source_file = str(wdir / GEMINI_STATE_REL_PATH)
    else:
        state_path = wdir / GEMINI_STATE_REL_PATH
        raw_state = _read_json_dict(state_path)
        binding = _normalize_binding(raw_state.get("pipeline"), "project")
        source_file = str(state_path)
        if not binding["dev_pipeline_doc_id"] and not binding["build_tracker_sheet_id"]:
            staging_raw = _read_json_dict(staging_binding_path)
            if staging_raw:
                binding = _normalize_binding(staging_raw, "project")
                source_file = str(staging_binding_path)
    return {
        "workspace_kind": kind,
        "binding_file": source_file,
        **binding,
    }


def save_pipeline_binding(
    workspace_dir: Path,
    *,
    doc_id: str | None = None,
    sheet_id: str | None = None,
    project_type: str | None = None,
) -> dict[str, Any]:
    """Persist pipeline bindings into course_config.json or gemini_state.json."""
    wdir = Path(workspace_dir).expanduser()
    current = load_pipeline_binding(wdir)
    updated = {
        "dev_pipeline_doc_id": (
            doc_id.strip() if doc_id is not None else current["dev_pipeline_doc_id"]
        ),
        "build_tracker_sheet_id": (
            sheet_id.strip() if sheet_id is not None else current["build_tracker_sheet_id"]
        ),
        "project_type": (
            project_type.strip()
            if project_type is not None and project_type.strip()
            else current["project_type"]
        ),
    }

    if current["workspace_kind"] == "course":
        cfg_path = wdir / "course_config.json"
        config: dict[str, Any] = {}
        try:
            loaded = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                config = loaded
        except (OSError, json.JSONDecodeError):
            config = {}
        sync_cfg = config.setdefault("sync", {})
        if not isinstance(sync_cfg, dict):
            sync_cfg = {}
            config["sync"] = sync_cfg
        sync_cfg["pipeline"] = updated
        save_json_atomic(cfg_path, config)
    else:
        state_path = wdir / GEMINI_STATE_REL_PATH
        raw_state: dict[str, Any] = {}
        if state_path.is_file():
            try:
                loaded = json.loads(state_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    raw_state = loaded
            except (OSError, json.JSONDecodeError):
                raw_state = {}
        raw_state["pipeline"] = updated
        save_json_atomic(state_path, raw_state)
    return load_pipeline_binding(wdir)


def ensure_sync_staging_gitignored(workspace_dir: Path) -> bool:
    """Ensure .sync_staging/ is present in .gitignore; return True if modified."""
    gitignore = Path(workspace_dir).expanduser() / ".gitignore"
    existing = ""
    if gitignore.is_file():
        existing = gitignore.read_text(encoding="utf-8", errors="replace")
    lines = [ln.strip() for ln in existing.splitlines()]
    if ".sync_staging/" in lines or ".sync_staging" in lines:
        return False
    prefix = "" if not existing or existing.endswith("\n") else "\n"
    gitignore.write_text(f"{existing}{prefix}.sync_staging/\n", encoding="utf-8")
    return True


def _default_cursor() -> dict[str, Any]:
    return {
        "spec_rev": "",
        "modules": {},
        "last_synced_utc": None,
        "last_error": None,
        "cursor_source": "none",
    }


def load_pipeline_state(workspace_dir: Path) -> dict[str, Any]:
    """Load .sync_staging/pipeline_state.json, with read-only legacy cursor fallback."""
    wdir = Path(workspace_dir).expanduser()
    primary = wdir / PIPELINE_STATE_REL_PATH
    if primary.is_file():
        try:
            raw = json.loads(primary.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return {
                    "spec_rev": str(raw.get("spec_rev") or "").strip(),
                    "modules": dict(raw.get("modules") or {})
                    if isinstance(raw.get("modules"), dict)
                    else {},
                    "last_synced_utc": raw.get("last_synced_utc") or None,
                    "last_error": raw.get("last_error") or None,
                    "cursor_source": "pipeline_state.json",
                }
        except (OSError, json.JSONDecodeError):
            pass

    legacy_json = wdir / LEGACY_JSON_REL_PATH
    if legacy_json.is_file():
        try:
            raw = json.loads(legacy_json.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                rev = str(
                    raw.get("spec_rev") or raw.get("rev") or raw.get("pipeline_rev") or ""
                ).strip()
                mods = raw.get("modules") if isinstance(raw.get("modules"), dict) else {}
                return {
                    "spec_rev": rev,
                    "modules": dict(mods),
                    "last_synced_utc": raw.get("last_synced_utc") or None,
                    "last_error": None,
                    "cursor_source": "legacy_json",
                }
        except (OSError, json.JSONDecodeError):
            pass

    legacy_txt = wdir / LEGACY_TXT_REL_PATH
    if legacy_txt.is_file():
        try:
            text = legacy_txt.read_text(encoding="utf-8", errors="replace").strip()
            match = _SPEC_REV_RE.search(text)
            rev = match.group(1) if match else text.splitlines()[0].strip() if text else ""
            return {
                "spec_rev": rev,
                "modules": {},
                "last_synced_utc": None,
                "last_error": None,
                "cursor_source": "legacy_txt",
            }
        except OSError:
            pass

    return _default_cursor()


def save_pipeline_state(workspace_dir: Path, state: dict[str, Any]) -> Path:
    """Persist .sync_staging/pipeline_state.json atomically without touching legacy files."""
    path = Path(workspace_dir).expanduser() / PIPELINE_STATE_REL_PATH
    payload = {
        "spec_rev": str(state.get("spec_rev") or "").strip(),
        "modules": dict(state.get("modules") or {})
        if isinstance(state.get("modules"), dict)
        else {},
        "last_synced_utc": state.get("last_synced_utc") or None,
        "last_error": state.get("last_error") or None,
    }
    save_json_atomic(path, payload)
    return path


def parse_pipeline_doc_delta(
    doc_text: str,
    previous_rev: str = "",
    *,
    include_part_b: bool = False,
) -> dict[str, Any]:
    """Extract Part A (and Part B only if invariant changed) plus Spec Rev and MOD-XX revisions."""
    lines = str(doc_text or "").splitlines()
    part_b_idx: int | None = None
    for idx, line in enumerate(lines):
        if _PART_B_HEADER_RE.match(line):
            part_b_idx = idx
            break

    part_a_text = "\n".join(lines[:part_b_idx] if part_b_idx is not None else lines).strip()
    spec_match = _SPEC_REV_RE.search(part_a_text) or _SPEC_REV_RE.search(doc_text or "")
    new_rev = spec_match.group(1).strip() if spec_match else ""

    rev_changed = bool(new_rev and new_rev != str(previous_rev or "").strip())
    part_b_invariant_changed = bool(rev_changed and _PART_B_INVARIANT_RE.search(part_a_text))
    read_part_b = bool(include_part_b or part_b_invariant_changed or part_b_idx is None)

    scanned_text = str(doc_text or "").strip() if read_part_b else part_a_text
    modules = {m.group(1): m.group(2) for m in _MOD_REV_RE.finditer(scanned_text)}

    return {
        "spec_rev": new_rev,
        "modules": modules,
        "part_b_truncated": part_b_idx is not None and not read_part_b,
        "part_b_invariant_changed": part_b_invariant_changed,
        "content": scanned_text,
    }


def _default_gdrive_export(doc_id: str) -> str:
    gdrive_bin = shutil.which("gdrive") or "gdrive"
    with tempfile.TemporaryDirectory() as tmpdir:
        out_file = Path(tmpdir) / "pipeline_export.txt"
        proc = subprocess.run(
            [gdrive_bin, "readonly", "export", doc_id, str(out_file), "--format", "txt"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
        if proc.returncode != 0:
            err = (
                proc.stderr or proc.stdout or f"gdrive exited with code {proc.returncode}"
            ).strip()
            raise RuntimeError(err)
        if out_file.is_file():
            return out_file.read_text(encoding="utf-8", errors="replace")
        return proc.stdout


def write_drive_sync_payload(
    workspace_dir: Path,
    *,
    summary: str = "",
    commit: str = "",
    status_note: str = "",
    spec_rev: str = "",
) -> Path:
    """Deterministically generate .sync_staging/drive_sync_payload.md with zero em/en dashes."""
    wdir = Path(workspace_dir).expanduser()
    binding = load_pipeline_binding(wdir)
    cursor = load_pipeline_state(wdir)
    active_rev = str(spec_rev or cursor.get("spec_rev") or "untracked").strip()

    clean_summary = _sanitize_no_dashes(
        summary.strip() or "Synced local pipeline state with no Part A summary provided."
    )
    clean_commit = _sanitize_no_dashes(commit.strip() or "N/A")
    clean_note = _sanitize_no_dashes(status_note.strip() or "Ready for Gemini Web reconciliation.")

    lines = [
        "# Drive Sync Payload",
        "",
        f"- Workspace: {wdir.name} ({binding['workspace_kind']})",
        f"- Project Type: {binding['project_type']}",
        f"- Spec Rev: {active_rev}",
        f"- Dev Pipeline Doc ID: {binding['dev_pipeline_doc_id'] or 'unset'}",
        f"- Build Tracker Sheet ID: {binding['build_tracker_sheet_id'] or 'unset'}",
        f"- Last Synced UTC: {cursor.get('last_synced_utc') or 'never'}",
        "",
        "## Part A Summary (Plain English)",
        clean_summary,
        "",
        "## Technical Commit and Status Notes",
        f"- Commit: {clean_commit}",
        f"- Status: {clean_note}",
    ]
    modules = cursor.get("modules") or {}
    if modules:
        lines.append("- Modules: " + ", ".join(f"{k}={v}" for k, v in sorted(modules.items())))
    if cursor.get("last_error"):
        lines.append(f"- Last Error: {_sanitize_no_dashes(str(cursor['last_error']))}")

    out_path = wdir / PAYLOAD_REL_PATH
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
    return out_path


def _capture_git_diff_stat(wdir: Path) -> str:
    """Return stripped `git diff --stat` output, or empty string on error."""
    try:
        proc = subprocess.run(
            ["git", "diff", "--stat"],
            cwd=str(wdir),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    if proc.returncode != 0:
        return ""
    return proc.stdout.strip()


def _sanitize_response_text(raw: str) -> str:
    """Strip outer code fences, unwrap bare triggers, and remove em/en dashes."""
    text = str(raw or "").strip()
    fence_match = _OUTER_FENCE_RE.match(text)
    if fence_match:
        text = fence_match.group(1).strip()
    text = _WRAPPED_TRIGGER_RE.sub(r"\1", text)
    return _sanitize_no_dashes(text)


def _append_session_ledger(wdir: Path, entry: str) -> Path:
    """Append a 1-line timestamped entry to .sync_staging/session_ledger.md."""
    ledger_path = Path(wdir).expanduser() / LEDGER_REL_PATH
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    clean_entry = " ".join(_sanitize_no_dashes(entry).splitlines()).strip()
    line = f"- {utc_now_iso()} | {clean_entry}\n"
    with ledger_path.open("a", encoding="utf-8") as fh:
        fh.write(line)
    return ledger_path


def write_iteration_handoff(
    workspace_dir: Path,
    *,
    comments: str = "",
    checks_output: str = "",
    triggers: str = "",
    include_git_diff: bool = True,
    spec_rev: str = "",
) -> dict[str, Any]:
    """Bundle handoff context into .sync_staging/handoff.md and drive_sync_payload.md."""
    wdir = Path(workspace_dir).expanduser()
    binding = load_pipeline_binding(wdir)
    cursor = load_pipeline_state(wdir)
    active_rev = str(spec_rev or cursor.get("spec_rev") or "untracked").strip()
    diff_stat = _capture_git_diff_stat(wdir) if include_git_diff else ""

    raw_triggers = [t.strip() for t in str(triggers or "").split(",") if t.strip()]
    bare_triggers = " ".join(_WRAPPED_TRIGGER_RE.sub(r"\1", t) for t in raw_triggers)
    clean_comments = _sanitize_no_dashes(comments.strip() or "No comments provided.")
    clean_checks = _sanitize_no_dashes(checks_output.strip())

    lines = [
        "# Iteration Handoff",
        "",
        f"- Workspace: {wdir.name} ({binding['workspace_kind']})",
        f"- Spec Rev: {active_rev}",
        f"- Dev Pipeline Doc ID: {binding['dev_pipeline_doc_id'] or 'unset'}",
    ]
    if bare_triggers:
        lines.append(f"- Requested Bare Triggers: {bare_triggers}")
    lines.extend(["", "## Feedback / Goal", clean_comments])
    if diff_stat:
        lines.extend(["", "## Git Diff Stat", "```text", _sanitize_no_dashes(diff_stat), "```"])
    if clean_checks:
        lines.extend(["", "## Checks Output", "```text", clean_checks, "```"])
    lines.extend(
        [
            "",
            "## Next Step",
            "Update LIVE_INBOX / Spec Rev in the bound Dev Pipeline Doc, or write the refined prompt to .sync_staging/response.md (keep all /commands and @mentions bare).",
        ]
    )

    handoff_path = wdir / HANDOFF_REL_PATH
    handoff_path.parent.mkdir(parents=True, exist_ok=True)
    handoff_path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")

    payload_path = write_drive_sync_payload(
        wdir,
        summary=clean_comments,
        status_note="Iteration handoff packaged in .sync_staging/handoff.md",
        spec_rev=active_rev,
    )
    ledger_path = _append_session_ledger(
        wdir,
        f"handoff | rev={active_rev} | git_diff={bool(diff_stat)} | {clean_comments[:80]}",
    )
    return {
        "ok": True,
        "handoff_path": str(handoff_path),
        "payload_path": str(payload_path),
        "ledger_path": str(ledger_path),
        "spec_rev": active_rev,
        "git_diff_included": bool(diff_stat),
    }


def read_iteration_response(
    workspace_dir: Path,
    *,
    response_file: str | None = None,
    allow_outside: bool = False,
) -> dict[str, Any]:
    """Read and sanitize .sync_staging/response.md (or custom path) behind an approval gate."""
    wdir = Path(workspace_dir).expanduser()
    cursor = load_pipeline_state(wdir)
    if response_file:
        candidate = Path(response_file).expanduser()
        target = candidate if candidate.is_absolute() else wdir / candidate
        target = check_workspace_boundary(target, active_root=wdir, allow_outside=allow_outside)
    else:
        target = wdir / RESPONSE_REL_PATH

    if not target.is_file():
        return {
            "ok": False,
            "error": f"No response found at {target}",
            "response_path": str(target),
            "approval_required": True,
        }

    raw = target.read_text(encoding="utf-8", errors="replace")
    if not raw.strip():
        return {
            "ok": False,
            "error": f"No response found at {target}",
            "response_path": str(target),
            "approval_required": True,
        }

    clean = _sanitize_response_text(raw)
    _append_session_ledger(
        wdir,
        f"response | rev={cursor.get('spec_rev') or 'untracked'} | source={target.name}",
    )
    return {
        "ok": True,
        "response_path": str(target),
        "response_text": clean,
        "spec_rev": cursor.get("spec_rev", ""),
        "approval_required": True,
    }


def pull_pipeline(
    workspace_dir: Path,
    *,
    doc_id: str | None = None,
    max_retries: int = 3,
    base_delay: float = 1.0,
    include_part_b: bool = False,
    write_payload_on_error: bool = False,
    export_fn: Callable[[str], str] | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    """Pull pipeline doc with exponential backoff and offline cache fallback."""
    wdir = Path(workspace_dir).expanduser()
    binding = load_pipeline_binding(wdir)
    cursor = load_pipeline_state(wdir)
    target_doc_id = (doc_id or binding.get("dev_pipeline_doc_id") or "").strip()

    if not target_doc_id:
        cursor["last_error"] = "No dev_pipeline_doc_id configured."
        save_pipeline_state(wdir, cursor)
        return {
            "ok": False,
            "offline_fallback": True,
            "attempts": 0,
            "binding": binding,
            "state": load_pipeline_state(wdir),
        }

    runner = export_fn or _default_gdrive_export
    last_error = ""
    raw_doc: str | None = None
    attempts = 0
    total_tries = max(1, int(max_retries) + 1)

    for attempt in range(total_tries):
        attempts = attempt + 1
        try:
            raw_doc = runner(target_doc_id)
            break
        except Exception as exc:  # noqa: BLE001
            last_error = str(exc).strip() or exc.__class__.__name__
            if attempt < total_tries - 1 and _RETRYABLE_ERR_RE.search(last_error):
                delay = max(0.0, float(base_delay)) * (2**attempt)
                if delay > 0:
                    sleep_fn(delay)
                continue
            break

    if raw_doc is None:
        cursor["last_error"] = last_error
        save_pipeline_state(wdir, cursor)
        payload_path = (
            write_drive_sync_payload(wdir, status_note=f"Offline fallback: {last_error}")
            if write_payload_on_error
            else None
        )
        return {
            "ok": False,
            "offline_fallback": True,
            "attempts": attempts,
            "error": last_error,
            "binding": binding,
            "state": load_pipeline_state(wdir),
            "payload_path": str(payload_path) if payload_path else None,
        }

    parsed = parse_pipeline_doc_delta(
        raw_doc,
        previous_rev=cursor.get("spec_rev", ""),
        include_part_b=include_part_b,
    )
    next_state = {
        "spec_rev": parsed["spec_rev"] or cursor.get("spec_rev", ""),
        "modules": parsed["modules"] or cursor.get("modules", {}),
        "last_synced_utc": utc_now_iso(),
        "last_error": None,
    }
    save_pipeline_state(wdir, next_state)
    return {
        "ok": True,
        "offline_fallback": False,
        "attempts": attempts,
        "part_b_truncated": parsed["part_b_truncated"],
        "part_b_invariant_changed": parsed["part_b_invariant_changed"],
        "binding": binding,
        "state": load_pipeline_state(wdir),
    }


def _emit_json(data: dict[str, Any]) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=True))


def _guard_or_exit(args: argparse.Namespace) -> Path | None:
    try:
        return check_workspace_boundary(
            Path(args.workspace),
            active_root=Path(args.active_workspace) if args.active_workspace else None,
            allow_outside=bool(args.allow_outside_workspace),
        )
    except WorkspaceBoundaryError as exc:
        _emit_json({"ok": False, "error": str(exc), "exit_code": 2})
        return None


def cmd_init(args: argparse.Namespace) -> int:
    wdir = _guard_or_exit(args)
    if wdir is None:
        return 2
    binding = save_pipeline_binding(
        wdir,
        doc_id=args.doc_id,
        sheet_id=args.sheet_id,
        project_type=args.project_type,
    )
    gitignore_updated = ensure_sync_staging_gitignored(wdir)
    _emit_json(
        {
            "ok": True,
            "binding": binding,
            "gitignore_updated": gitignore_updated,
        }
    )
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    wdir = Path(args.workspace).expanduser().resolve()
    binding = load_pipeline_binding(wdir)
    state = load_pipeline_state(wdir)
    _emit_json({"ok": True, "binding": binding, "state": state})
    return 0


def cmd_pull(args: argparse.Namespace) -> int:
    wdir = _guard_or_exit(args)
    if wdir is None:
        return 2
    result = pull_pipeline(
        wdir,
        doc_id=args.doc_id,
        max_retries=args.max_retries,
        base_delay=args.base_delay,
        include_part_b=bool(args.include_part_b),
        write_payload_on_error=bool(args.write_payload_on_error),
    )
    _emit_json(result)
    return 0


def cmd_write_payload(args: argparse.Namespace) -> int:
    wdir = _guard_or_exit(args)
    if wdir is None:
        return 2
    out_path = write_drive_sync_payload(
        wdir,
        summary=args.summary,
        commit=args.commit,
        status_note=args.status_note,
        spec_rev=args.spec_rev,
    )
    _emit_json({"ok": True, "payload_path": str(out_path)})
    return 0


def cmd_iterate(args: argparse.Namespace) -> int:
    wdir = _guard_or_exit(args)
    if wdir is None:
        return 2
    result = write_iteration_handoff(
        wdir,
        comments=args.comments,
        checks_output=args.checks_output,
        triggers=args.triggers,
        include_git_diff=not bool(args.no_git_diff),
        spec_rev=args.spec_rev,
    )
    _emit_json(result)
    return 0


def cmd_read_response(args: argparse.Namespace) -> int:
    wdir = _guard_or_exit(args)
    if wdir is None:
        return 2
    try:
        result = read_iteration_response(
            wdir,
            response_file=args.response_file or None,
            allow_outside=bool(args.allow_outside_workspace),
        )
    except WorkspaceBoundaryError as exc:
        _emit_json({"ok": False, "error": str(exc), "exit_code": 2})
        return 2
    _emit_json(result)
    return 0


def _add_write_guard_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--workspace", "--workspace-dir", dest="workspace", default=".")
    parser.add_argument("--active-workspace", default="", help="Override active workspace root")
    parser.add_argument("--allow-outside-workspace", action="store_true")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Modular Dev Pipeline Sync CLI for courses and projects"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Register pipeline IDs and gitignore .sync_staging/")
    _add_write_guard_args(p_init)
    p_init.add_argument("--doc-id", default=None, help="Google Doc ID for Dev Pipeline")
    p_init.add_argument("--sheet-id", default=None, help="Google Sheet ID for Build Tracker")
    p_init.add_argument("--project-type", default=None, help="course or project")
    p_init.set_defaults(func=cmd_init)

    p_status = sub.add_parser("status", help="Read local pipeline binding and sync cursor offline")
    p_status.add_argument("--workspace", "--workspace-dir", dest="workspace", default=".")
    p_status.set_defaults(func=cmd_status)

    p_pull = sub.add_parser("pull", help="Pull Dev Pipeline delta via gdrive with offline fallback")
    _add_write_guard_args(p_pull)
    p_pull.add_argument("--doc-id", default=None)
    p_pull.add_argument("--max-retries", type=int, default=3)
    p_pull.add_argument("--base-delay", type=float, default=1.0)
    p_pull.add_argument("--include-part-b", action="store_true")
    p_pull.add_argument("--write-payload-on-error", action="store_true")
    p_pull.set_defaults(func=cmd_pull)

    p_pay = sub.add_parser("write-payload", help="Write .sync_staging/drive_sync_payload.md")
    _add_write_guard_args(p_pay)
    p_pay.add_argument("--summary", default="", help="Plain-English Part A summary")
    p_pay.add_argument("--commit", default="", help="Commit hash or ref")
    p_pay.add_argument("--status-note", default="", help="Technical status note")
    p_pay.add_argument("--spec-rev", default="", help="Explicit Spec Rev override")
    p_pay.set_defaults(func=cmd_write_payload)

    p_iter = sub.add_parser("iterate", help="Bundle handoff context into .sync_staging/handoff.md")
    _add_write_guard_args(p_iter)
    p_iter.add_argument("--comments", default="", help="Feedback or iteration goal")
    p_iter.add_argument("--checks-output", default="", help="Recent test or check output")
    p_iter.add_argument("--triggers", default="", help="Comma-separated bare triggers")
    p_iter.add_argument("--no-git-diff", action="store_true", help="Skip git diff --stat")
    p_iter.add_argument("--spec-rev", default="", help="Explicit Spec Rev override")
    p_iter.set_defaults(func=cmd_iterate)

    p_resp = sub.add_parser("read-response", help="Read and sanitize .sync_staging/response.md")
    _add_write_guard_args(p_resp)
    p_resp.add_argument("--response-file", default="", help="Optional custom response path")
    p_resp.set_defaults(func=cmd_read_response)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
