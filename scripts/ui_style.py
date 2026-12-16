#!/usr/bin/env python3
"""Pure-stdlib deterministic styling engine for Brightspace Study Sync."""

from __future__ import annotations

import copy
import json
import os
import re
import shutil
import sys
import unicodedata
from pathlib import Path
from typing import Any

DEFAULT_MASCOT: list[str] = [
    r" /\_/\ ",
    r"( o.o )",
    r" > ^ < ",
]

DEFAULT_STYLE: dict[str, Any] = {
    "schema_version": 1,
    "preset": "cat_compact",
    "density": "standard",
    "glyph_mode": "auto",
    "show_banner": True,
    "show_footer": True,
    "max_width": 78,
    "no_color": False,
    "mascot": list(DEFAULT_MASCOT),
    "mascot_file": "",
    "panel": {
        "accent_hex": "#1A73E8",
        "gradient_preset": "solid",
        "show_mascot_badge": True,
    },
}

PRESETS: dict[str, dict[str, Any]] = {
    "cat_compact": {
        "preset": "cat_compact",
        "density": "standard",
        "glyph_mode": "auto",
        "show_banner": True,
        "show_footer": True,
        "mascot": list(DEFAULT_MASCOT),
    },
    "minimal": {
        "preset": "minimal",
        "density": "compact",
        "glyph_mode": "auto",
        "show_banner": True,
        "show_footer": False,
        "mascot": [],
    },
    "plain": {
        "preset": "plain",
        "density": "compact",
        "glyph_mode": "ascii",
        "show_banner": True,
        "show_footer": True,
        "no_color": True,
        "mascot": [],
    },
}

_STATUS_MARKERS: dict[str, dict[str, tuple[str, str]]] = {
    "unicode": {
        "ready": ("\U0001f7e2", "Ready"),
        "warn": ("\U0001f7e1", "Warn"),
        "error": ("\U0001f534", "Error"),
        "disabled": ("\u26aa", "Off"),
        "not_installed": ("\u26aa", "Off"),
    },
    "ascii": {
        "ready": ("[OK]", "Ready"),
        "warn": ("[!]", "Warn"),
        "error": ("[ERR]", "Error"),
        "disabled": ("[--]", "Off"),
        "not_installed": ("[--]", "Off"),
    },
}

_ACTIVE_PRIORITY: dict[str, int] = {
    "error": 0,
    "warn": 1,
    "ready": 2,
}

_INACTIVE_STATUSES = {"disabled", "not_installed"}
_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
_MAX_MASCOT_LINES = 6
_MAX_MASCOT_COLS = 24


def configure_windows_stdio() -> None:
    """Safely configure UTF-8 stdio on Windows without failing on redirected streams."""
    if sys.platform != "win32":
        return
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def deep_merge(base: dict[str, Any], override: dict[str, Any] | None) -> dict[str, Any]:
    """Recursively merge override onto base without mutating either dictionary."""
    result = copy.deepcopy(base)
    if not isinstance(override, dict):
        return result
    for key, val in override.items():
        if isinstance(val, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], val)
        else:
            result[key] = copy.deepcopy(val)
    return result


def display_width(text: str) -> int:
    """Compute terminal column width using unicodedata.east_asian_width."""
    clean = _ANSI_RE.sub("", str(text or ""))
    width = 0
    for ch in clean:
        if unicodedata.combining(ch):
            continue
        eaw = unicodedata.east_asian_width(ch)
        width += 2 if eaw in ("W", "F") else 1
    return width


def truncate_display(text: str, max_cols: int) -> str:
    """Truncate text so its display_width does not exceed max_cols."""
    if max_cols <= 0:
        return ""
    if display_width(text) <= max_cols:
        return text
    out: list[str] = []
    used = 0
    for ch in text:
        w = 0 if unicodedata.combining(ch) else (2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1)
        if used + w > max_cols:
            break
        out.append(ch)
        used += w
    return "".join(out)


def sanitize_output(text: str, strip_ansi: bool = False) -> str:
    """Remove em/en dashes and optionally strip ANSI escape sequences."""
    cleaned = str(text or "").replace("\u2014", "-").replace("\u2013", "-")
    if strip_ansi:
        cleaned = _ANSI_RE.sub("", cleaned)
    return cleaned


def _resolve_glyph_mode(style: dict[str, Any], env: dict[str, str] | None = None) -> str:
    env_map = env if env is not None else os.environ
    if style.get("no_color") or env_map.get("NO_COLOR") or str(env_map.get("TERM") or "").strip().lower() == "dumb":
        return "ascii"
    mode = str(style.get("glyph_mode") or "auto").strip().lower()
    if mode in ("ascii", "unicode"):
        return mode
    return "unicode"


def get_personal_config_dir(env: dict[str, str] | None = None) -> Path:
    """Return update-safe personal config directory outside the plugin repo."""
    env_map = env if env is not None else os.environ
    for key in ("PLUGIN_DATA", "CLAUDE_PLUGIN_DATA"):
        val = str(env_map.get(key) or "").strip()
        if val:
            return Path(val).expanduser()
    xdg = str(env_map.get("XDG_CONFIG_HOME") or "").strip()
    base = Path(xdg).expanduser() if xdg else (Path.home() / ".config")
    return base / "brightspace-study-sync"


def get_personal_config_path(env: dict[str, str] | None = None) -> Path:
    """Return persistent personal style.json path."""
    return get_personal_config_dir(env) / "style.json"


def get_workspace_config_path(workspace_dir: str | Path | None = None) -> Path | None:
    """Return gitignored workspace .brightspace-sync/style.json path if workspace_dir is given."""
    if not workspace_dir:
        return None
    return Path(workspace_dir).expanduser() / ".brightspace-sync" / "style.json"


def _read_json_dict(path: Path | None) -> dict[str, Any]:
    if path is None or not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def load_safe_mascot_file(mascot_path: str | Path, config_dir: str | Path) -> list[str]:
    """Load custom mascot lines with strict traversal, line count, and column caps."""
    if not mascot_path or not config_dir:
        return list(DEFAULT_MASCOT)
    try:
        base_dir = Path(config_dir).expanduser().resolve()
        raw_p = Path(mascot_path).expanduser()
        candidate = (base_dir / raw_p).resolve() if not raw_p.is_absolute() else raw_p.resolve()
        if not candidate.is_relative_to(base_dir):
            return list(DEFAULT_MASCOT)
        if not candidate.is_file():
            return list(DEFAULT_MASCOT)
        lines = candidate.read_text(encoding="utf-8").splitlines()
        if not lines or len(lines) > _MAX_MASCOT_LINES:
            return list(DEFAULT_MASCOT)
        cleaned: list[str] = []
        for line in lines:
            san = sanitize_output(line, strip_ansi=True)
            if display_width(san) > _MAX_MASCOT_COLS:
                return list(DEFAULT_MASCOT)
            cleaned.append(san)
        return cleaned
    except (OSError, ValueError, RuntimeError):
        return list(DEFAULT_MASCOT)


def _apply_preset(style: dict[str, Any], preset_name: str) -> dict[str, Any]:
    preset = PRESETS.get(preset_name)
    if not preset:
        return style
    return deep_merge(style, preset)


def load_style(
    cli_flags: dict[str, Any] | None = None,
    workspace_dir: str | Path | None = None,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Resolve style through the 5-tier precedence chain."""
    env_map = env if env is not None else os.environ
    flags = cli_flags or {}

    personal_path = get_personal_config_path(env_map)
    personal_cfg = _read_json_dict(personal_path)
    ws_path = get_workspace_config_path(workspace_dir)
    ws_cfg = _read_json_dict(ws_path)

    style = copy.deepcopy(DEFAULT_STYLE)

    # Tier 4 & 3: personal config, then workspace config (apply preset before layer keys)
    for layer in (personal_cfg, ws_cfg):
        if isinstance(layer.get("preset"), str) and layer["preset"] in PRESETS:
            style = _apply_preset(style, layer["preset"])
        style = deep_merge(style, layer)

    # Tier 2: environment variables
    env_preset = str(env_map.get("BSS_STYLE_PRESET") or "").strip()
    if env_preset in PRESETS:
        style = _apply_preset(style, env_preset)
    env_glyph = str(env_map.get("BSS_GLYPH_MODE") or "").strip().lower()
    if env_glyph in ("auto", "ascii", "unicode"):
        style["glyph_mode"] = env_glyph

    term_dumb = str(env_map.get("TERM") or "").strip().lower() == "dumb"
    no_color_env = bool(env_map.get("NO_COLOR"))
    clicolor_force = str(env_map.get("CLICOLOR_FORCE") or "").strip() not in ("", "0")
    if no_color_env or term_dumb:
        style["no_color"] = True
        style["glyph_mode"] = "ascii"
    elif clicolor_force and not style.get("no_color"):
        style["no_color"] = False

    # Tier 1: CLI flags
    if flags.get("style") and str(flags["style"]) in PRESETS:
        style = _apply_preset(style, str(flags["style"]))
    if flags.get("compact"):
        style["density"] = "compact"
        style["show_footer"] = False
    if flags.get("plain"):
        style = _apply_preset(style, "plain")
    if flags.get("no_color"):
        style["no_color"] = True
        style["glyph_mode"] = "ascii"

    # Clamp max_width to 60..78 respecting terminal width
    term_cols = shutil.get_terminal_size(fallback=(78, 24)).columns
    requested_width = int(style.get("max_width") or 78)
    style["max_width"] = max(60, min(78, requested_width, max(60, term_cols)))

    # Validate panel.accent_hex
    panel = style.setdefault("panel", {})
    accent = str(panel.get("accent_hex") or "#1A73E8").strip()
    if not _HEX_COLOR_RE.match(accent):
        accent = "#1A73E8"
    panel["accent_hex"] = accent
    grad = str(panel.get("gradient_preset") or "solid").strip().lower()
    if grad not in {"solid", "subtle-accent", "ocean-mist", "warm-dusk"}:
        grad = "solid"
    panel["gradient_preset"] = grad
    panel.setdefault("show_mascot_badge", True)

    # Safe custom mascot resolution
    mascot_file = str(style.get("mascot_file") or "").strip()
    if mascot_file and style.get("mascot") != []:
        cfg_dir = ws_path.parent if (ws_path and ws_cfg.get("mascot_file")) else personal_path.parent
        style["mascot"] = load_safe_mascot_file(mascot_file, cfg_dir)

    style["resolved_glyph_mode"] = _resolve_glyph_mode(style, env_map)
    return style


def format_status(status: str, style: dict[str, Any] | None = None) -> str:
    """Return glyph + explicit text label for a status key."""
    st = style or DEFAULT_STYLE
    mode = st.get("resolved_glyph_mode") or _resolve_glyph_mode(st)
    table = _STATUS_MARKERS["ascii" if mode == "ascii" else "unicode"]
    key = str(status or "not_installed").strip().lower()
    marker, label = table.get(key, table["not_installed"])
    return f"{marker} {label}"


def sort_plugins(items: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Split and sort plugins into (active, inactive) lists."""
    active: list[dict[str, Any]] = []
    inactive: list[dict[str, Any]] = []
    for item in items:
        st = str(item.get("status") or "not_installed").strip().lower()
        if st in _INACTIVE_STATUSES:
            inactive.append(item)
        else:
            active.append(item)

    active.sort(key=lambda x: (_ACTIVE_PRIORITY.get(str(x.get("status") or "").lower(), 9), str(x.get("name") or "").lower()))
    inactive.sort(key=lambda x: str(x.get("name") or "").lower())
    return active, inactive


def render_banner(title: str, subtitle: str = "", style: dict[str, Any] | None = None) -> str:
    """Render a compact side-by-side cat banner inside its own fenced text block."""
    st = style or load_style()
    if not st.get("show_banner", True):
        return ""
    max_w = max(60, min(78, int(st.get("max_width") or 78)))
    strip_ansi = bool(st.get("no_color", False))
    mode = st.get("resolved_glyph_mode") or _resolve_glyph_mode(st)
    sep = "-" if mode == "ascii" else "\u00b7"
    raw_title = str(title or "").strip()
    if raw_title.lower().startswith("brightspace study sync"):
        header_line = raw_title
    elif raw_title:
        header_line = f"Brightspace Study Sync {sep} {raw_title}"
    else:
        header_line = "Brightspace Study Sync"
    sub_line = str(subtitle or "").strip() or "Ready"
    rule_len = min(max(30, max(display_width(header_line), display_width(sub_line))), max_w - 11)
    rule_line = "-" * rule_len

    mascot = st.get("mascot") if isinstance(st.get("mascot"), list) else []
    use_mascot = bool(mascot) and st.get("density") != "compact"

    inner: list[str] = []
    if use_mascot:
        right_lines = [header_line, sub_line, rule_line]
        row_count = max(len(mascot), len(right_lines))
        for idx in range(row_count):
            raw_left = str(mascot[idx]).strip() if idx < len(mascot) else ""
            if idx == 1:
                left = truncate_display(raw_left, 9).ljust(9)
            else:
                left = truncate_display(f" {raw_left} " if raw_left else "", 9).ljust(9)
            right = right_lines[idx] if idx < len(right_lines) else ""
            inner.append(truncate_display(f" {left} {right}".rstrip(), max_w))
    else:
        inner.append(truncate_display(header_line, max_w))
        if subtitle:
            inner.append(truncate_display(sub_line, max_w))
        inner.append(truncate_display(rule_line, max_w))

    body = "\n".join(inner)
    return sanitize_output(f"```text\n{body}\n```", strip_ansi=strip_ansi)


def render_table(rows: list[dict[str, Any]], style: dict[str, Any] | None = None) -> str:
    """Render sorted active and inactive groups as Markdown headings + 3-column tables."""
    st = style or load_style()
    strip_ansi = bool(st.get("no_color", False))
    active, inactive = sort_plugins(rows)
    sections: list[str] = []

    def _build_section(heading: str, group_rows: list[dict[str, Any]]) -> str:
        out = [f"#### {heading}", "", "| Tool | Status | Details |", "| :--- | :--- | :--- |"]
        for row in group_rows:
            name = str(row.get("name") or "").replace("|", "/")
            status_cell = format_status(str(row.get("status") or "not_installed"), st)
            detail = str(row.get("detail") or "").replace("|", "/").replace("\n", " ").strip()
            out.append(f"| {name} | {status_cell} | {detail} |")
        return "\n".join(out)

    if active:
        sections.append(_build_section("Enabled", active))
    if inactive:
        sections.append(_build_section("Not Installed / Disabled", inactive))
    if not sections:
        sections.append(_build_section("Status", []))

    return sanitize_output("\n\n".join(sections), strip_ansi=strip_ansi)


def render_progress(current: int, total: int, label: str = "", style: dict[str, Any] | None = None) -> str:
    """Render a deterministic Unicode or ASCII progress bar."""
    st = style or load_style()
    mode = st.get("resolved_glyph_mode") or _resolve_glyph_mode(st)
    strip_ansi = bool(st.get("no_color", False))
    safe_total = max(1, int(total))
    safe_cur = max(0, min(int(current), safe_total))
    width = 20
    filled = int(round((safe_cur / safe_total) * width))
    fill_ch = "#" if mode == "ascii" else "\u2588"
    empty_ch = "-" if mode == "ascii" else "\u2591"
    bar = f"[{fill_ch * filled}{empty_ch * (width - filled)}]"
    pct = int(round((safe_cur / safe_total) * 100))
    prefix = f"{label} " if label else ""
    return sanitize_output(f"{prefix}{bar} {safe_cur}/{safe_total} ({pct}%)", strip_ansi=strip_ansi)


def set_nested_key(data: dict[str, Any], dotted_key: str, raw_value: str) -> dict[str, Any]:
    """Parse a string value and assign it into a nested dict path."""
    parts = [p.strip() for p in dotted_key.split(".") if p.strip()]
    if not parts:
        raise ValueError("Empty key.")
    val: Any = raw_value
    low = raw_value.strip().lower()
    if low == "true":
        val = True
    elif low == "false":
        val = False
    elif raw_value.strip().isdigit():
        val = int(raw_value.strip())
    if parts == ["panel", "accent_hex"] and not _HEX_COLOR_RE.match(str(val).strip()):
        raise ValueError("panel.accent_hex must be a 6-digit hex color like #1A73E8.")

    out = copy.deepcopy(data)
    cur = out
    for part in parts[:-1]:
        nxt = cur.get(part)
        if not isinstance(nxt, dict):
            nxt = {}
            cur[part] = nxt
        cur = nxt
    cur[parts[-1]] = val
    return out
