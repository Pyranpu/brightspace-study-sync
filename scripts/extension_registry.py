#!/usr/bin/env python3
"""Declarative Extension SDK and Registry for Brightspace Study Sync.

Discovers, validates, enables/disables, and dispatches bundled first-party
extensions and external user/community extensions using schema_version "1.0"
extension.json manifests.

Pure Python 3.10+ standard library only.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

MANIFEST_FILENAME = "extension.json"
SCHEMA_VERSION = "1.0"
VALID_CATEGORIES = frozenset(
    {"study", "research", "compiler", "integration", "adapter", "dev"}
)
VALID_TIERS = frozenset({"first_party", "community", "dev_optional"})
VALID_ACTION_KINDS = frozenset({"tool", "command", "prompt"})
VALID_CARD_SLOTS = frozenset({"launcher", "sidebar", "research", "settings"})
_EXT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,40}$")
_TOOL_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{2,64}$")
_CMD_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")
_SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:[-+][A-Za-z0-9.-]+)?$")
_REQUIRED_STR_FIELDS = ("schema_version", "id", "name", "version", "description", "category", "tier")


def _default_repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _default_user_root() -> Path:
    return Path.home() / ".brightspace-study-sync" / "extensions"


def _state_path(state_file: Path | None = None) -> Path:
    if state_file is not None:
        return Path(state_file).expanduser()
    env_state = os.environ.get("BSS_EXTENSIONS_STATE", "").strip()
    if env_state:
        return Path(env_state).expanduser()
    return Path.home() / ".brightspace-study-sync" / "extensions_state.json"


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".ext_", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(payload, fh, ensure_ascii=True, indent=2)
            fh.write("\n")
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _load_json_dict(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _check_safe_rel_path(ext_root: Path, raw_path: Any, label: str, errors: list[str]) -> Path | None:
    if not isinstance(raw_path, str) or not raw_path.strip():
        errors.append(f"{label} must be a non-empty relative path string.")
        return None
    text = raw_path.strip()
    lower = text.lower()
    if lower.startswith(("http://", "https://", "file://", "javascript:", "data:")):
        errors.append(f"{label} must not be a URL: {text!r}")
        return None
    candidate_raw = Path(text)
    if candidate_raw.is_absolute() or text.startswith(("/", "\\")):
        errors.append(f"{label} must be a relative path inside the extension: {text!r}")
        return None
    if ".." in candidate_raw.parts:
        errors.append(f"{label} must not contain '..' traversal segments: {text!r}")
        return None
    root_resolved = ext_root.resolve()
    resolved = (root_resolved / candidate_raw).resolve()
    try:
        if not resolved.is_relative_to(root_resolved):
            errors.append(f"{label} escapes extension directory: {text!r}")
            return None
    except AttributeError:
        if str(root_resolved) not in (str(resolved), *(str(p) for p in resolved.parents)):
            errors.append(f"{label} escapes extension directory: {text!r}")
            return None
    return resolved


def validate_extension_manifest(
    ext_dir: str | Path,
    manifest: dict[str, Any] | None = None,
    check_files: bool = True,
) -> tuple[bool, list[str], dict[str, Any]]:
    """Validate an extension directory and its extension.json manifest."""
    ext_root = Path(ext_dir).expanduser().resolve()
    errors: list[str] = []
    if manifest is None:
        manifest_path = ext_root / MANIFEST_FILENAME
        if not manifest_path.is_file():
            return False, [f"Missing {MANIFEST_FILENAME} in {ext_root}"], {}
        try:
            loaded = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            return False, [f"Invalid JSON in {manifest_path}: {exc}"], {}
        if not isinstance(loaded, dict):
            return False, [f"{MANIFEST_FILENAME} must contain a top-level JSON object."], {}
        manifest = loaded

    for field in _REQUIRED_STR_FIELDS:
        val = manifest.get(field)
        if not isinstance(val, str) or not val.strip():
            errors.append(f"Missing or invalid required string field: {field}")

    if manifest.get("schema_version") != SCHEMA_VERSION:
        errors.append(
            f"Unsupported schema_version: {manifest.get('schema_version')!r} (expected {SCHEMA_VERSION!r})."
        )

    ext_id = str(manifest.get("id") or "").strip()
    if ext_id and not _EXT_ID_RE.match(ext_id):
        errors.append(f"Invalid id {ext_id!r}; expected lowercase slug matching {_EXT_ID_RE.pattern}.")

    version = str(manifest.get("version") or "").strip()
    if version and not _SEMVER_RE.match(version):
        errors.append(f"Invalid version {version!r}; expected semantic version like '0.7.3'.")

    category = str(manifest.get("category") or "").strip()
    if category and category not in VALID_CATEGORIES:
        errors.append(f"Invalid category {category!r}; expected one of {sorted(VALID_CATEGORIES)}.")

    tier = str(manifest.get("tier") or "").strip()
    if tier and tier not in VALID_TIERS:
        errors.append(f"Invalid tier {tier!r}; expected one of {sorted(VALID_TIERS)}.")

    if "default_enabled" in manifest and not isinstance(manifest["default_enabled"], bool):
        errors.append("default_enabled must be a boolean.")

    if "requires" in manifest and not isinstance(manifest["requires"], (list, dict)):
        errors.append("requires must be a list or object.")

    if "workspace_contract" in manifest and not isinstance(manifest["workspace_contract"], dict):
        errors.append("workspace_contract must be an object.")

    cli_commands = manifest.get("cli_commands")
    if cli_commands is not None:
        if not isinstance(cli_commands, list):
            errors.append("cli_commands must be an array.")
        else:
            seen_cmds: set[str] = set()
            for idx, entry in enumerate(cli_commands):
                label = f"cli_commands[{idx}]"
                if not isinstance(entry, dict):
                    errors.append(f"{label} must be an object.")
                    continue
                cname = str(entry.get("name") or "").strip()
                if not _CMD_NAME_RE.match(cname):
                    errors.append(f"{label}.name {cname!r} is invalid.")
                elif cname in seen_cmds:
                    errors.append(f"Duplicate cli_command name: {cname!r}")
                seen_cmds.add(cname)
                resolved = _check_safe_rel_path(ext_root, entry.get("script"), f"{label}.script", errors)
                if check_files and resolved is not None and not resolved.is_file():
                    errors.append(f"{label}.script does not exist: {entry.get('script')!r}")
                if not isinstance(entry.get("description", ""), str):
                    errors.append(f"{label}.description must be a string.")

    mcp_tools = manifest.get("mcp_tools")
    if mcp_tools is not None:
        if not isinstance(mcp_tools, list):
            errors.append("mcp_tools must be an array.")
        else:
            seen_tools: set[str] = set()
            for idx, entry in enumerate(mcp_tools):
                label = f"mcp_tools[{idx}]"
                if not isinstance(entry, dict):
                    errors.append(f"{label} must be an object.")
                    continue
                tname = str(entry.get("name") or "").strip()
                if not _TOOL_NAME_RE.match(tname):
                    errors.append(f"{label}.name {tname!r} is invalid.")
                elif tname in seen_tools:
                    errors.append(f"Duplicate mcp_tool name: {tname!r}")
                seen_tools.add(tname)
                resolved = _check_safe_rel_path(ext_root, entry.get("module"), f"{label}.module", errors)
                if check_files and resolved is not None and not resolved.is_file():
                    errors.append(f"{label}.module does not exist: {entry.get('module')!r}")
                handler = str(entry.get("handler") or "").strip()
                if not handler or not handler.isidentifier():
                    errors.append(f"{label}.handler {handler!r} must be a valid Python identifier.")
                if "inputSchema" in entry and not isinstance(entry["inputSchema"], dict):
                    errors.append(f"{label}.inputSchema must be an object.")

    panel_cards = manifest.get("panel_cards")
    if panel_cards is not None:
        if not isinstance(panel_cards, list):
            errors.append("panel_cards must be an array.")
        else:
            seen_cards: set[str] = set()
            for idx, card in enumerate(panel_cards):
                label = f"panel_cards[{idx}]"
                if not isinstance(card, dict):
                    errors.append(f"{label} must be an object.")
                    continue
                cid = str(card.get("id") or "").strip()
                if not cid or not _CMD_NAME_RE.match(cid):
                    errors.append(f"{label}.id {cid!r} is invalid.")
                elif cid in seen_cards:
                    errors.append(f"Duplicate panel_card id: {cid!r}")
                seen_cards.add(cid)
                if not isinstance(card.get("title"), str) or not card["title"].strip():
                    errors.append(f"{label}.title must be a non-empty string.")
                slot = str(card.get("slot") or "launcher").strip()
                if slot not in VALID_CARD_SLOTS:
                    errors.append(f"{label}.slot {slot!r} invalid; expected one of {sorted(VALID_CARD_SLOTS)}.")
                actions = card.get("actions", [])
                if not isinstance(actions, list):
                    errors.append(f"{label}.actions must be an array.")
                else:
                    for aidx, action in enumerate(actions):
                        alabel = f"{label}.actions[{aidx}]"
                        if not isinstance(action, dict):
                            errors.append(f"{alabel} must be an object.")
                            continue
                        if not isinstance(action.get("id"), str) or not action["id"].strip():
                            errors.append(f"{alabel}.id must be a non-empty string.")
                        if not isinstance(action.get("label"), str) or not action["label"].strip():
                            errors.append(f"{alabel}.label must be a non-empty string.")
                        kind = str(action.get("kind") or "").strip()
                        if kind not in VALID_ACTION_KINDS:
                            errors.append(
                                f"{alabel}.kind {kind!r} invalid; expected one of {sorted(VALID_ACTION_KINDS)}."
                            )
                        elif not isinstance(action.get(kind), str) or not action[kind].strip():
                            errors.append(f"{alabel}.{kind} must be a non-empty string.")

    for list_field in ("skills", "templates", "hooks"):
        entries = manifest.get(list_field)
        if entries is None:
            continue
        if not isinstance(entries, list):
            errors.append(f"{list_field} must be an array of relative paths.")
            continue
        for idx, rel in enumerate(entries):
            resolved = _check_safe_rel_path(ext_root, rel, f"{list_field}[{idx}]", errors)
            if check_files and resolved is not None:
                if list_field in ("skills", "templates") and not resolved.is_dir():
                    errors.append(f"{list_field}[{idx}] directory does not exist: {rel!r}")
                elif list_field == "hooks" and not resolved.is_file():
                    errors.append(f"{list_field}[{idx}] file does not exist: {rel!r}")

    return len(errors) == 0, errors, manifest


def load_extension_state(state_file: Path | None = None) -> dict[str, Any]:
    path = _state_path(state_file)
    data = _load_json_dict(path)
    enabled_map = data.get("enabled")
    return {"enabled": enabled_map if isinstance(enabled_map, dict) else {}}


def _resolve_enabled_flag(
    ext_id: str,
    manifest: dict[str, Any],
    global_enabled: dict[str, Any],
    course_overrides: dict[str, Any],
) -> bool:
    course_entry = course_overrides.get(ext_id)
    if isinstance(course_entry, dict) and isinstance(course_entry.get("enabled"), bool):
        return course_entry["enabled"]
    if isinstance(global_enabled.get(ext_id), bool):
        return global_enabled[ext_id]
    if isinstance(manifest.get("default_enabled"), bool):
        return manifest["default_enabled"]
    return True


def _discovery_roots(
    repo_root: Path | None = None,
    user_root: Path | None = None,
) -> list[tuple[str, Path]]:
    roots: list[tuple[str, Path]] = []
    bundled = (Path(repo_root).expanduser() if repo_root else _default_repo_root()) / "extensions"
    roots.append(("bundled", bundled))
    user = Path(user_root).expanduser() if user_root is not None else _default_user_root()
    roots.append(("user", user))
    env_raw = os.environ.get("BSS_EXTENSIONS_DIR", "").strip()
    if env_raw:
        for chunk in env_raw.split(os.pathsep):
            cleaned = chunk.strip()
            if cleaned:
                roots.append(("env", Path(cleaned).expanduser()))
    return roots


def discover_extensions(
    repo_root: str | Path | None = None,
    user_root: str | Path | None = None,
    course_dir: str | Path | None = None,
    state_file: Path | None = None,
) -> list[dict[str, Any]]:
    """Discover and validate extensions with precedence: bundled < user < BSS_EXTENSIONS_DIR."""
    global_state = load_extension_state(state_file)
    global_enabled = global_state.get("enabled", {})
    course_overrides: dict[str, Any] = {}
    if course_dir:
        cfg = _load_json_dict(Path(course_dir).expanduser() / "course_config.json")
        raw_ext = cfg.get("extensions")
        if isinstance(raw_ext, dict):
            course_overrides = raw_ext

    by_id: dict[str, dict[str, Any]] = {}
    for source_tier, root in _discovery_roots(
        Path(repo_root) if repo_root else None,
        Path(user_root) if user_root is not None else None,
    ):
        if not root.is_dir():
            continue
        for child in sorted(root.iterdir(), key=lambda p: p.name.lower()):
            if not child.is_dir() or child.name.startswith("_") or child.name.startswith("."):
                continue
            manifest_path = child / MANIFEST_FILENAME
            if not manifest_path.is_file():
                continue
            valid, errors, manifest = validate_extension_manifest(child)
            ext_id = str(manifest.get("id") or child.name).strip()
            enabled = valid and _resolve_enabled_flag(ext_id, manifest, global_enabled, course_overrides)
            record = {
                "id": ext_id,
                "name": str(manifest.get("name") or ext_id),
                "version": str(manifest.get("version") or "0.0.0"),
                "description": str(manifest.get("description") or ""),
                "category": str(manifest.get("category") or "study"),
                "tier": str(manifest.get("tier") or ("first_party" if source_tier == "bundled" else "community")),
                "default_enabled": bool(manifest.get("default_enabled", True)),
                "enabled": enabled,
                "valid": valid,
                "errors": errors,
                "source_tier": source_tier,
                "root_dir": str(child.resolve()),
                "cli_commands": manifest.get("cli_commands") or [],
                "mcp_tools": manifest.get("mcp_tools") or [],
                "panel_cards": manifest.get("panel_cards") or [],
                "skills": manifest.get("skills") or [],
                "templates": manifest.get("templates") or [],
                "hooks": manifest.get("hooks") or [],
                "workspace_contract": manifest.get("workspace_contract") or {},
            }
            by_id[ext_id] = record

    return [by_id[k] for k in sorted(by_id.keys())]


def set_extension_enabled(
    ext_id: str,
    enabled: bool,
    course_dir: str | Path | None = None,
    state_file: Path | None = None,
) -> dict[str, Any]:
    """Persist enabled/disabled flag globally or inside a course_config.json."""
    cleaned_id = str(ext_id or "").strip()
    if not _EXT_ID_RE.match(cleaned_id):
        raise ValueError(f"Invalid extension id: {ext_id!r}")
    flag = bool(enabled)
    if course_dir:
        cfg_path = Path(course_dir).expanduser() / "course_config.json"
        if not cfg_path.is_file():
            raise FileNotFoundError(f"course_config.json not found in {course_dir}")
        cfg = _load_json_dict(cfg_path)
        ext_map = cfg.get("extensions")
        if not isinstance(ext_map, dict):
            ext_map = {}
        entry = ext_map.get(cleaned_id)
        if not isinstance(entry, dict):
            entry = {}
        entry["enabled"] = flag
        ext_map[cleaned_id] = entry
        cfg["extensions"] = ext_map
        _atomic_write_json(cfg_path, cfg)
        return {"scope": "course", "id": cleaned_id, "enabled": flag, "path": str(cfg_path)}

    path = _state_path(state_file)
    state = load_extension_state(path)
    state["enabled"][cleaned_id] = flag
    _atomic_write_json(path, state)
    return {"scope": "global", "id": cleaned_id, "enabled": flag, "path": str(path)}


def get_enabled_panel_cards(
    repo_root: str | Path | None = None,
    user_root: str | Path | None = None,
    course_dir: str | Path | None = None,
    state_file: Path | None = None,
) -> list[dict[str, Any]]:
    """Return declarative panel_cards contributed by valid enabled extensions."""
    cards: list[dict[str, Any]] = []
    for ext in discover_extensions(repo_root=repo_root, user_root=user_root, course_dir=course_dir, state_file=state_file):
        if not ext["enabled"] or not ext["valid"]:
            continue
        for card in ext["panel_cards"]:
            if isinstance(card, dict):
                cards.append({
                    **card,
                    "extension_id": ext["id"],
                    "extension_name": ext["name"],
                    "tier": ext["tier"],
                })
    return cards


def get_enabled_mcp_tools(
    repo_root: str | Path | None = None,
    user_root: str | Path | None = None,
    course_dir: str | Path | None = None,
    state_file: Path | None = None,
) -> list[dict[str, Any]]:
    """Return MCP tool definitions contributed by valid enabled extensions."""
    tools: list[dict[str, Any]] = []
    for ext in discover_extensions(repo_root=repo_root, user_root=user_root, course_dir=course_dir, state_file=state_file):
        if not ext["enabled"] or not ext["valid"]:
            continue
        for tool in ext["mcp_tools"]:
            if isinstance(tool, dict):
                tools.append({
                    **tool,
                    "extension_id": ext["id"],
                    "root_dir": ext["root_dir"],
                })
    return tools


def invoke_mcp_tool(
    tool_name: str,
    args: dict[str, Any],
    repo_root: str | Path | None = None,
    user_root: str | Path | None = None,
    course_dir: str | Path | None = None,
    state_file: Path | None = None,
) -> Any:
    """Dynamically load and invoke a handler declared by an enabled extension."""
    target = None
    for tool in get_enabled_mcp_tools(repo_root=repo_root, user_root=user_root, course_dir=course_dir, state_file=state_file):
        if tool.get("name") == tool_name:
            target = tool
            break
    if target is None:
        raise LookupError(f"Extension MCP tool not found or disabled: {tool_name!r}")

    ext_root = Path(target["root_dir"]).resolve()
    errors: list[str] = []
    module_path = _check_safe_rel_path(ext_root, target.get("module"), "module", errors)
    if errors or module_path is None or not module_path.is_file():
        raise ValueError(errors[0] if errors else f"Module not found for tool {tool_name!r}")

    mod_name = f"bss_ext_{target['extension_id'].replace('-', '_')}_{module_path.stem}"
    spec = importlib.util.spec_from_file_location(mod_name, module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load module spec for {module_path}")
    module = importlib.util.module_from_spec(spec)
    scripts_dir = str(module_path.parent)
    added_path = False
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
        added_path = True
    try:
        spec.loader.exec_module(module)
        handler_name = str(target.get("handler") or "")
        handler = getattr(module, handler_name, None)
        if not callable(handler):
            raise AttributeError(f"Handler {handler_name!r} is not callable in {module_path.name}")
        return handler(args)
    finally:
        if added_path and scripts_dir in sys.path:
            sys.path.remove(scripts_dir)


def run_cli_command(
    ext_id: str,
    cmd_name: str,
    argv: list[str] | None = None,
    repo_root: str | Path | None = None,
    user_root: str | Path | None = None,
    course_dir: str | Path | None = None,
    state_file: Path | None = None,
) -> int:
    """Execute a declared cli_command script for an enabled extension."""
    exts = discover_extensions(repo_root=repo_root, user_root=user_root, course_dir=course_dir, state_file=state_file)
    ext = next((e for e in exts if e["id"] == ext_id), None)
    if ext is None:
        raise LookupError(f"Extension not found: {ext_id!r}")
    if not ext["valid"]:
        raise ValueError(f"Extension {ext_id!r} manifest is invalid: {'; '.join(ext['errors'])}")
    if not ext["enabled"]:
        raise PermissionError(f"Extension {ext_id!r} is disabled.")
    cmd_entry = next((c for c in ext["cli_commands"] if c.get("name") == cmd_name), None)
    if cmd_entry is None:
        raise LookupError(f"CLI command {cmd_name!r} not declared by extension {ext_id!r}")

    ext_root = Path(ext["root_dir"]).resolve()
    errors: list[str] = []
    script_path = _check_safe_rel_path(ext_root, cmd_entry.get("script"), "script", errors)
    if errors or script_path is None or not script_path.is_file():
        raise ValueError(errors[0] if errors else f"Script missing for {ext_id}:{cmd_name}")

    proc = subprocess.run([sys.executable, str(script_path), *(argv or [])])
    return int(proc.returncode)


def sync_extension_skills(
    target_skills_dir: str | Path,
    repo_root: str | Path | None = None,
    user_root: str | Path | None = None,
    state_file: Path | None = None,
) -> list[str]:
    """Copy skills directories from valid enabled extensions into target_skills_dir."""
    dst_root = Path(target_skills_dir).expanduser()
    dst_root.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    for ext in discover_extensions(repo_root=repo_root, user_root=user_root, state_file=state_file):
        if not ext["enabled"] or not ext["valid"]:
            continue
        ext_root = Path(ext["root_dir"]).resolve()
        for rel_skill in ext["skills"]:
            errors: list[str] = []
            skill_dir = _check_safe_rel_path(ext_root, rel_skill, "skill", errors)
            if errors or skill_dir is None or not skill_dir.is_dir():
                continue
            skill_name = skill_dir.name
            if not skill_name or skill_name in ("skills", ".", ".."):
                continue
            target = dst_root / skill_name
            if target.exists():
                shutil.rmtree(target)
            shutil.copytree(skill_dir, target)
            copied.append(skill_name)
    return copied


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Brightspace Study Sync Extension Registry.")
    sub = parser.add_subparsers(dest="ext_cmd", required=True)

    p_list = sub.add_parser("list", help="List discovered extensions.")
    p_list.add_argument("--course-dir", default="", help="Optional course directory for overrides.")
    p_list.add_argument("--json", action="store_true", help="Emit JSON output.")

    p_val = sub.add_parser("validate", help="Validate one extension directory.")
    p_val.add_argument("path", help="Path to extension directory containing extension.json.")
    p_val.add_argument("--json", action="store_true", help="Emit JSON output.")

    p_vall = sub.add_parser("validate-all", help="Validate all discovered extensions.")
    p_vall.add_argument("--json", action="store_true", help="Emit JSON output.")

    p_en = sub.add_parser("enable", help="Enable an extension by id.")
    p_en.add_argument("ext_id", help="Extension id.")
    p_en.add_argument("--course-dir", default="", help="Optional course directory override.")

    p_dis = sub.add_parser("disable", help="Disable an extension by id.")
    p_dis.add_argument("ext_id", help="Extension id.")
    p_dis.add_argument("--course-dir", default="", help="Optional course directory override.")

    p_run = sub.add_parser("run", help="Run a CLI command declared by an enabled extension.")
    p_run.add_argument("ext_id", help="Extension id.")
    p_run.add_argument("cmd_name", help="Declared CLI command name.")
    p_run.add_argument("args", nargs=argparse.REMAINDER, help="Arguments forwarded after --.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    cmd = args.ext_cmd

    if cmd == "list":
        exts = discover_extensions(course_dir=args.course_dir or None)
        if args.json:
            print(json.dumps(exts, ensure_ascii=True, indent=2))
        else:
            if not exts:
                print("No extensions discovered.")
            for ext in exts:
                status = "enabled" if ext["enabled"] else ("invalid" if not ext["valid"] else "disabled")
                print(f"{ext['id']} ({ext['version']}) [{ext['tier']}/{ext['category']}] - {status}")
        return 0

    if cmd == "validate":
        ok, errors, manifest = validate_extension_manifest(args.path)
        payload = {"ok": ok, "path": str(Path(args.path).expanduser().resolve()), "id": manifest.get("id", ""), "errors": errors}
        if args.json:
            print(json.dumps(payload, ensure_ascii=True, indent=2))
        else:
            if ok:
                print(f"[OK] {payload['id']} ({payload['path']})")
            else:
                print(f"[FAIL] {payload['path']}")
                for err in errors:
                    print(f"  - {err}")
        return 0 if ok else 1

    if cmd == "validate-all":
        exts = discover_extensions()
        bad = [e for e in exts if not e["valid"]]
        payload = {
            "ok": len(bad) == 0,
            "total": len(exts),
            "invalid": len(bad),
            "extensions": [{"id": e["id"], "valid": e["valid"], "errors": e["errors"], "root_dir": e["root_dir"]} for e in exts],
        }
        if args.json:
            print(json.dumps(payload, ensure_ascii=True, indent=2))
        else:
            for e in exts:
                tag = "[OK]" if e["valid"] else "[FAIL]"
                print(f"{tag} {e['id']} ({e['source_tier']})")
                for err in e["errors"]:
                    print(f"  - {err}")
            print(f"Validated {len(exts)} extension(s); {len(bad)} invalid.")
        return 0 if not bad else 1

    if cmd in ("enable", "disable"):
        res = set_extension_enabled(args.ext_id, cmd == "enable", course_dir=args.course_dir or None)
        print(json.dumps(res, ensure_ascii=True))
        return 0

    if cmd == "run":
        fwd = list(args.args)
        if fwd and fwd[0] == "--":
            fwd = fwd[1:]
        return run_cli_command(args.ext_id, args.cmd_name, fwd)

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
