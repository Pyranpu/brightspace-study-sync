"""Stdlib-only 5-server Google Workspace MCP detector and 3-tier setup selector."""

from __future__ import annotations

import argparse
from collections.abc import Iterable, Mapping
import json
from pathlib import Path
import sys
from typing import Any
from urllib.parse import urlparse
import urllib.request

CANONICAL_SERVERS: dict[str, tuple[str, ...]] = {
    "drivemcp": ("drivemcp", "gws-drive", "google-drive", "gdrive"),
    "docsmcp": ("docsmcp", "gws-docs", "google-docs", "gdocs"),
    "sheetsmcp": ("sheetsmcp", "gws-sheets", "google-sheets", "gsheets"),
    "slidesmcp": ("slidesmcp", "gws-slides", "google-slides", "gslides"),
    "calendarmcp": ("calendarmcp", "gws-calendar", "google-calendar", "gcalendar"),
}

_ALIAS_TO_CANONICAL: dict[str, str] = {
    alias.lower(): canonical
    for canonical, aliases in CANONICAL_SERVERS.items()
    for alias in aliases
}


def default_config_paths(
    home_dir: Path | str | None = None,
    workspace_dir: Path | str | None = None,
) -> list[Path]:
    """Return MCP config paths ordered from highest to lowest precedence."""
    home = Path(home_dir) if home_dir is not None else Path.home()
    paths: list[Path] = []
    if workspace_dir is not None:
        paths.append(Path(workspace_dir) / ".agents" / "mcp_config.json")
        paths.append(Path(workspace_dir) / ".mcp.json")
    paths.append(home / ".gemini" / "config" / "mcp_config.json")
    paths.append(home / ".gemini" / "antigravity" / "mcp_config.json")
    paths.append(home / ".claude.json")
    return paths


def _empty_server_record() -> dict[str, Any]:
    return {
        "present": False,
        "enabled": False,
        "disabled": False,
        "matched_name": None,
        "source_file": None,
        "disabled_tools": [],
    }


def _extract_servers_mapping(payload: Any) -> Mapping[str, Any]:
    if not isinstance(payload, Mapping):
        return {}
    for key in ("mcpServers", "servers"):
        candidate = payload.get(key)
        if isinstance(candidate, Mapping):
            return candidate
    return {}


def _normalize_disabled_tools(raw_tools: Any) -> list[str]:
    if not isinstance(raw_tools, list):
        return []
    return [str(tool) for tool in raw_tools if isinstance(tool, str) and tool.strip()]


def detect_workspace_mcp(
    *,
    home_dir: Path | str | None = None,
    workspace_dir: Path | str | None = None,
    config_paths: Iterable[Path | str] | None = None,
) -> dict[str, Any]:
    """Scan MCP config files and detect the 5 canonical Workspace MCP servers."""
    if config_paths is not None:
        paths = [Path(p) for p in config_paths]
    else:
        paths = default_config_paths(home_dir=home_dir, workspace_dir=workspace_dir)

    servers: dict[str, dict[str, Any]] = {
        canonical: _empty_server_record() for canonical in CANONICAL_SERVERS
    }
    scanned_paths: list[str] = []
    existing_paths: list[str] = []
    errors: list[dict[str, str]] = []

    for path in paths:
        path_str = str(path)
        scanned_paths.append(path_str)
        if not path.is_file():
            continue

        try:
            raw_text = path.read_text(encoding="utf-8")
            payload = json.loads(raw_text)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            errors.append({"path": path_str, "error": str(exc)})
            continue

        existing_paths.append(path_str)
        server_map = _extract_servers_mapping(payload)
        for server_name, entry in server_map.items():
            if not isinstance(server_name, str) or not isinstance(entry, Mapping):
                continue
            canonical = _ALIAS_TO_CANONICAL.get(server_name.strip().lower())
            if canonical is None or servers[canonical]["present"]:
                continue

            disabled = bool(entry.get("disabled", False))
            servers[canonical] = {
                "present": True,
                "enabled": not disabled,
                "disabled": disabled,
                "matched_name": server_name,
                "source_file": path_str,
                "disabled_tools": _normalize_disabled_tools(entry.get("disabledTools")),
            }

    present_servers = [name for name, info in servers.items() if info["present"]]
    enabled_servers = [name for name, info in servers.items() if info["enabled"]]

    return {
        "servers": servers,
        "scanned_paths": scanned_paths,
        "existing_paths": existing_paths,
        "errors": errors,
        "present_servers": present_servers,
        "enabled_servers": enabled_servers,
        "any_enabled": bool(enabled_servers),
        "all_enabled": len(enabled_servers) == len(CANONICAL_SERVERS),
    }


def fetch_readonly_export(url: str, timeout: int = 15) -> dict[str, Any]:
    """Fetch a readonly export URL via stdlib urllib.request."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"Unsupported readonly export URL: {url!r}")

    req = urllib.request.Request(
        url,
        headers={"User-Agent": "brightspace-study-sync-mcp-detect/1.0"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw_bytes = resp.read()
        status = getattr(resp, "status", None)
        if status is None and hasattr(resp, "getcode"):
            status = resp.getcode()
        headers = getattr(resp, "headers", None)
        content_type = headers.get("Content-Type", "") if headers is not None else ""
        charset = "utf-8"
        if headers is not None and hasattr(headers, "get_content_charset"):
            charset = headers.get_content_charset() or "utf-8"
        final_url = resp.geturl() if hasattr(resp, "geturl") else url

    return {
        "url": final_url,
        "status": status,
        "content_type": content_type,
        "content": raw_bytes.decode(charset, errors="replace"),
    }


def select_workspace_tier(
    detection: Mapping[str, Any],
    *,
    readonly_export_url: str | None = None,
    prefer_manual: bool = False,
) -> dict[str, Any]:
    """Select the active 3-tier Google Workspace integration strategy."""
    servers = detection.get("servers", {})
    enabled_servers = [
        name for name in CANONICAL_SERVERS if servers.get(name, {}).get("enabled", False)
    ]
    disabled_servers = [
        name for name in CANONICAL_SERVERS if servers.get(name, {}).get("disabled", False)
    ]
    missing_servers = [
        name for name in CANONICAL_SERVERS if not servers.get(name, {}).get("present", False)
    ]

    if prefer_manual:
        return {
            "tier": 2,
            "name": "manual_handoff",
            "label": "Gemini Web manual copy-paste handoff",
            "reason": "Manual handoff requested by caller.",
            "enabled_servers": enabled_servers,
            "disabled_servers": disabled_servers,
            "missing_servers": missing_servers,
        }

    if readonly_export_url and readonly_export_url.strip():
        return {
            "tier": 0,
            "name": "readonly_export",
            "label": "Zero-setup readonly export pull",
            "reason": "Readonly export URL provided for zero-setup pull.",
            "readonly_export_url": readonly_export_url.strip(),
            "enabled_servers": enabled_servers,
            "disabled_servers": disabled_servers,
            "missing_servers": missing_servers,
        }

    if enabled_servers:
        return {
            "tier": 1,
            "name": "workspace_mcp",
            "label": "Local Workspace MCP + automated OAuth",
            "reason": f"Enabled Workspace MCP servers detected: {', '.join(enabled_servers)}.",
            "enabled_servers": enabled_servers,
            "disabled_servers": disabled_servers,
            "missing_servers": missing_servers,
        }

    return {
        "tier": 2,
        "name": "manual_handoff",
        "label": "Gemini Web manual copy-paste handoff",
        "reason": "No enabled Workspace MCP servers or readonly export URL available.",
        "enabled_servers": enabled_servers,
        "disabled_servers": disabled_servers,
        "missing_servers": missing_servers,
    }


def _format_summary(detection: Mapping[str, Any], tier: Mapping[str, Any]) -> str:
    lines = [
        f"Selected Tier: Tier {tier['tier']} ({tier['label']})",
        f"Reason: {tier['reason']}",
        "Servers:",
    ]
    servers = detection.get("servers", {})
    for canonical in CANONICAL_SERVERS:
        info = servers.get(canonical, {})
        if not info.get("present"):
            status = "missing"
        elif info.get("enabled"):
            status = f"enabled ({info.get('matched_name')})"
        else:
            status = f"disabled ({info.get('matched_name')})"
        tools = info.get("disabled_tools") or []
        tools_note = f" [disabledTools: {', '.join(tools)}]" if tools else ""
        lines.append(f"  - {canonical}: {status}{tools_note}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Detect the 5 canonical Google Workspace MCP servers and select setup tier."
    )
    parser.add_argument(
        "--workspace",
        type=Path,
        default=None,
        help="Optional workspace root containing .agents/mcp_config.json.",
    )
    parser.add_argument(
        "--readonly-export-url",
        default=None,
        help="Optional readonly export URL to select Tier 0.",
    )
    parser.add_argument(
        "--prefer-manual",
        action="store_true",
        help="Force Tier 2 Gemini Web manual copy-paste handoff.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit full detection and tier selection payload as JSON.",
    )
    args = parser.parse_args(argv)

    detection = detect_workspace_mcp(workspace_dir=args.workspace)
    tier = select_workspace_tier(
        detection,
        readonly_export_url=args.readonly_export_url,
        prefer_manual=args.prefer_manual,
    )
    if args.json:
        print(json.dumps({"detection": detection, "tier": tier}, indent=2))
    else:
        print(_format_summary(detection, tier))
    return 0


if __name__ == "__main__":
    sys.exit(main())
