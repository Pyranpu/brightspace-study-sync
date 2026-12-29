#!/usr/bin/env python3
"""Environment and plugin health diagnostics for Brightspace Study Sync."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import sys
from pathlib import Path
from typing import Any

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 9495


def _default_repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _check_python_version() -> dict[str, Any]:
    ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    ok = sys.version_info >= (3, 10)
    return {
        "name": "python_version",
        "status": "ok" if ok else "fail",
        "detail": f"Python {ver} ({sys.executable})" if ok else f"Python {ver} < 3.10 required",
    }


def _is_windowsapps_stub_path(path_str: str) -> bool:
    if not path_str:
        return False
    low = path_str.replace("/", "\\").lower()
    if "\\microsoft\\windowsapps\\" in low or low.endswith("\\windowsapps\\python.exe") or "windowsapps" in low:
        return True
    try:
        p = Path(path_str)
        if p.exists() and p.is_file() and p.stat().st_size == 0:
            return True
    except OSError:
        return False
    return False


def _check_windowsapps_stub() -> dict[str, Any]:
    exe = str(sys.executable or "")
    exe_is_stub = "windowsapps" in exe.lower()
    if exe_is_stub:
        return {
            "name": "windowsapps_stub",
            "status": "fail",
            "detail": f"Active interpreter is a WindowsApps Store stub: {exe}",
        }

    path_stubs: list[str] = []
    for candidate in ("python", "python3"):
        found = shutil.which(candidate)
        if found and _is_windowsapps_stub_path(found):
            path_stubs.append(found)

    if path_stubs:
        joined = ", ".join(dict.fromkeys(path_stubs))
        return {
            "name": "windowsapps_stub",
            "status": "warn",
            "detail": (
                f"Active interpreter is OK ({exe}), but PATH resolves a WindowsApps/0-byte stub: {joined}"
            ),
        }

    return {
        "name": "windowsapps_stub",
        "status": "ok",
        "detail": f"No WindowsApps Store stub detected ({exe})",
    }


def _check_utf8_stdio() -> dict[str, Any]:
    stdin_enc = str(getattr(sys.stdin, "encoding", "") or "")
    stdout_enc = str(getattr(sys.stdout, "encoding", "") or "")
    env_utf8 = os.environ.get("PYTHONUTF8", "")
    utf8_mode = bool(getattr(sys.flags, "utf8_mode", 0))

    stdin_ok = stdin_enc.lower().replace("-", "") == "utf8"
    stdout_ok = stdout_enc.lower().replace("-", "") == "utf8"
    if (stdin_ok and stdout_ok) or utf8_mode:
        return {
            "name": "utf8_stdio",
            "status": "ok",
            "detail": (
                f"UTF-8 ready (stdin={stdin_enc or 'unknown'}, stdout={stdout_enc or 'unknown'}, "
                f"PYTHONUTF8={env_utf8 or 'unset'}, utf8_mode={int(utf8_mode)})"
            ),
        }

    return {
        "name": "utf8_stdio",
        "status": "warn",
        "detail": (
            f"Non-UTF-8 stdio detected (stdin={stdin_enc or 'unknown'}, stdout={stdout_enc or 'unknown'}, "
            f"PYTHONUTF8={env_utf8 or 'unset'}). Use python -X utf8 or set PYTHONUTF8=1."
        ),
    }


def _check_mcp_json(repo_root: Path) -> dict[str, Any]:
    mcp_path = repo_root / ".mcp.json"
    if not mcp_path.is_file():
        return {
            "name": "mcp_json",
            "status": "fail",
            "detail": f"Missing {mcp_path}",
        }
    try:
        data = json.loads(mcp_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {
            "name": "mcp_json",
            "status": "fail",
            "detail": f"Invalid JSON in {mcp_path}: {exc}",
        }
    servers = data.get("mcpServers") if isinstance(data, dict) else None
    sp = servers.get("study_panel") if isinstance(servers, dict) else None
    if not isinstance(sp, dict):
        return {
            "name": "mcp_json",
            "status": "fail",
            "detail": f"{mcp_path} is missing mcpServers.study_panel entry",
        }
    return {
        "name": "mcp_json",
        "status": "ok",
        "detail": f"Valid .mcp.json with mcpServers.study_panel ({mcp_path})",
    }


def _check_hooks_json(repo_root: Path) -> dict[str, Any]:
    hooks_path = repo_root / "hooks" / "hooks.json"
    if not hooks_path.is_file():
        return {
            "name": "hooks_json",
            "status": "fail",
            "detail": f"Missing {hooks_path}",
        }
    try:
        data = json.loads(hooks_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {
            "name": "hooks_json",
            "status": "fail",
            "detail": f"Invalid JSON in {hooks_path}: {exc}",
        }
    if not isinstance(data, dict) or not isinstance(data.get("hooks"), dict):
        return {
            "name": "hooks_json",
            "status": "fail",
            "detail": f"{hooks_path} must be a JSON object with a top-level 'hooks' object",
        }
    events = ", ".join(sorted(data["hooks"].keys()))
    return {
        "name": "hooks_json",
        "status": "ok",
        "detail": f"Valid hooks/hooks.json (events: {events or 'none'})",
    }


def _check_study_panel_port(host: str, port: int) -> dict[str, Any]:
    addr = f"{host}:{port}"
    try:
        with socket.create_connection((host, port), timeout=0.25):
            return {
                "name": "study_panel_port",
                "status": "ok",
                "detail": f"Study Panel port {addr} is reachable (listener active)",
            }
    except OSError:
        pass

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind((host, port))
        return {
            "name": "study_panel_port",
            "status": "ok",
            "detail": f"Study Panel port {addr} is bindable (ready)",
        }
    except OSError as exc:
        return {
            "name": "study_panel_port",
            "status": "warn",
            "detail": f"Study Panel port {addr} is neither reachable nor bindable: {exc}",
        }
    finally:
        sock.close()


def run_doctor(
    repo_root: Path | None = None,
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
) -> dict[str, Any]:
    """Run Brightspace Study Sync environment and config diagnostics."""
    root = Path(repo_root) if repo_root is not None else _default_repo_root()
    checks = [
        _check_python_version(),
        _check_windowsapps_stub(),
        _check_utf8_stdio(),
        _check_mcp_json(root),
        _check_hooks_json(root),
        _check_study_panel_port(host, int(port)),
    ]
    summary = {"ok": 0, "warn": 0, "fail": 0}
    for chk in checks:
        st = chk.get("status", "fail")
        if st in summary:
            summary[st] += 1
    return {
        "ok": summary["fail"] == 0,
        "repo_root": str(root),
        "host": host,
        "port": int(port),
        "checks": checks,
        "summary": summary,
    }


def _format_text_report(report: dict[str, Any]) -> str:
    lines = [f"Brightspace Study Sync Doctor ({report['repo_root']})"]
    for chk in report["checks"]:
        tag = chk["status"].upper().ljust(4)
        lines.append(f"[{tag}] {chk['name']}: {chk['detail']}")
    s = report["summary"]
    lines.append(f"Summary: ok={s['ok']} warn={s['warn']} fail={s['fail']}")
    return "\n".join(lines)


def cmd_doctor(args: Any) -> int:
    """CLI handler suitable for wiring as a course_sync.py subcommand."""
    host = str(getattr(args, "host", DEFAULT_HOST) or DEFAULT_HOST)
    port = int(getattr(args, "port", DEFAULT_PORT) or DEFAULT_PORT)
    repo_root_raw = getattr(args, "repo_root", None)
    repo_root = Path(repo_root_raw) if repo_root_raw else None
    report = run_doctor(repo_root=repo_root, host=host, port=port)
    if getattr(args, "json", False):
        print(json.dumps(report, indent=2, ensure_ascii=True))
    else:
        print(_format_text_report(report))
    return 0 if report["ok"] else 1


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Brightspace Study Sync environment diagnostics")
    parser.add_argument("--json", action="store_true", help="Print diagnostic report as JSON")
    parser.add_argument("--host", default=DEFAULT_HOST, help="Study Panel host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Study Panel port (default: 9495)")
    parser.add_argument("--repo-root", default=None, help="Override repository root directory")
    args = parser.parse_args(argv)
    return cmd_doctor(args)


if __name__ == "__main__":
    raise SystemExit(main())
