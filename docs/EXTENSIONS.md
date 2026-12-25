# Authoring Extensions for Brightspace Study Sync

Extensions plug into Brightspace Study Sync using a declarative `extension.json` (`schema_version: "1.0"`) manifest and the shared per-course workspace contract (`course_config.json` and `manifest.json`), with zero edits to core ingestion or the MCP App server.

> **Workspace Scope:** Course files belong in `<COURSE_CODE>/` folders under `Brightspace-Courses`. Plugin code belongs in `brightspace-study-sync`. Companion Antigravity plugins (`agy-fast`, `Usage Monitor`, `Ponytail`) remain external and optional.

## Discovery Precedence & Locations

`scripts/extension_registry.py` discovers extensions in order (later tiers override earlier ones with the same `id`):

1. **Bundled:** `<repo_root>/extensions/<id>/extension.json` (directories starting with `_` or `.` are skipped, e.g. `extensions/_template/`).
2. **User / Community:** `~/.brightspace-study-sync/extensions/<id>/extension.json`.
3. **Environment Override:** `BSS_EXTENSIONS_DIR` (`os.pathsep`-separated directories, useful for local development and CI tests).

Enable/disable state persists globally in `~/.brightspace-study-sync/extensions_state.json`, with optional per-course overrides in `<course_dir>/course_config.json` under `extensions.<id>.enabled`.

## Quickstart: Build a New Extension

1. Copy `extensions/_template/` to `~/.brightspace-study-sync/extensions/<your-id>/` (or `extensions/<your-id>/` for a bundled PR).
2. Update `id`, `name`, `description`, `version`, `category`, `tier`, and `author` in `extension.json`.
3. Implement your CLI or MCP handler in Python 3.10+ standard library only under `scripts/`.
4. Validate and test:

```bash
python scripts/course_sync.py extensions validate ~/.brightspace-study-sync/extensions/<your-id>
python scripts/course_sync.py extensions list
python -m unittest discover -s ~/.brightspace-study-sync/extensions/<your-id>/tests -v
```

## Declarative `extension.json` Schema (v1.0)

| Field | Required | Description |
| :--- | :--- | :--- |
| `schema_version` | Yes | Must be `"1.0"`. |
| `id` | Yes | Lowercase slug matching `^[a-z0-9][a-z0-9-]{1,40}$`. |
| `name` | Yes | Display name shown in the Study Panel Extensions Manager. |
| `version` | Yes | Semantic version string (e.g. `"0.8.0"`). |
| `description` | Yes | Short plain-English summary. |
| `category` | Yes | One of: `study`, `research`, `compiler`, `integration`, `adapter`, `dev`. |
| `tier` | Yes | One of: `first_party`, `community`, `dev_optional`. |
| `default_enabled` | No | Boolean (default `true`; set `false` for optional dev tooling). |
| `min_bss_version` | No | Minimum BSS version string. |
| `author` | No | Object with `name` and optional `url`. |
| `workspace_contract` | No | Declares `reads`, `writes`, `respects_strictness`, and `notebooklm_isolated`. |
| `cli_commands` | No | Array of `{name, script, description}` executed via `course_sync.py extensions run <id> <name> [-- args...]`. |
| `mcp_tools` | No | Array of `{name, module, handler, description, inputSchema}` exposed dynamically by `study_panel_mcp.py` when enabled. |
| `panel_cards` | No | Array of `{id, title, subtitle, slot, actions}` rendered safely inside the Study Panel. Action `kind` is `"tool"`, `"prompt"`, or `"command"`. |
| `skills` | No | Array of relative skill directories copied automatically by `install.ps1`/`install.sh` when `default_enabled` is not `false`. |
| `templates` | No | Array of relative template directories bundled with the extension. |
| `hooks` | No | Array of relative hook files. |

## Security & Isolation Rules

1. **No path traversal or remote code:** Every path in `script`, `module`, `skills`, `templates`, and `hooks` must be a relative path resolving strictly inside the extension directory (`Path.resolve().is_relative_to(ext_root)`). Absolute paths, `..` segments, and URLs (`http://`, `https://`, `file://`, `data:`, `javascript:`) are rejected.
2. **SEP-1865 MCP App CSP:** Keep `_meta.ui.csp` empty (`{"connectDomains": [], "resourceDomains": []}`) in `study_panel_mcp.py`. Panel cards are rendered strictly with DOM `textContent`, never `innerHTML`.
3. **Assessment exclusions:** Never read, index, or generate study material from manifest items with `status == "excluded_assessment"`.
4. **NotebookLM source isolation:** Write generated outputs (flashcards, drills, lint reports, custom styles) under `notes/<id>/` or `style-guides/`, never inside `sources/` or `pages/`.
5. **Respect `locked: true` and `strictness_level`:** Never rename or overwrite locked manifest items. Keep `sources/03-Discovery-Reports/` (`is_discovery_quarantined: true`) excluded from primary refereed quotas.
6. **Zero runtime pip dependencies:** Keep extension scripts on Python 3.10+ stdlib (guard optional packages like `python-docx` or `pymupdf` lazily with helpful install hints).

## CLI Reference

```bash
python scripts/course_sync.py extensions list [--course-dir <DIR>] [--json]
python scripts/course_sync.py extensions validate <EXT_DIR> [--json]
python scripts/course_sync.py extensions validate-all [--json]
python scripts/course_sync.py extensions enable <EXT_ID> [--course-dir <DIR>]
python scripts/course_sync.py extensions disable <EXT_ID> [--course-dir <DIR>]
python scripts/course_sync.py extensions run <EXT_ID> <CMD_NAME> -- [args...]
```

## Bundled First-Party Extensions (v0.8.0)

| Extension ID | Category | Default | Notes |
| :--- | :--- | :--- | :--- |
| `chrome-brightspace-bridge` | `integration` | Enabled | MV3 Chrome extension (`chrome-extension/`) for one-click Brightspace download syncing to `127.0.0.1:9495` with dynamic custom-port `Open Study Panel` links (Desktop only; excluded on Android). |
| `claude-code` | `adapter` | Enabled | Claude Code skills (`course-init`, `course-ingest`, `course-qa`, `course-sources`). |
| `research` | `research` | Enabled | `paper_fetch.py`, `research_pipeline.py`, `zotero_sync.py` (strictly zero shadow-library defaults). |
| `anki` | `study` | Enabled | `anki_sync.py`, `ext_anki_push` MCP handler, `BSS_Atomic_v1` card templates. |
| `study-compilers` | `compiler` | Enabled | `compile_study_guide.py`, `pdf_slide_indexer.py`, `diff_docx.py`, `check_docx_visual_qa.py`. |
| `notion-hub` | `integration` | Enabled | Master Notion Semester Hub planner wrapper and `/notion-hub` skill. |
| `style-linter` | `study` | Enabled | Transparent writing style linter, hardened LaTeX stripping, `ext_style_lint` MCP tool. |
| `dev-pipeline` | `dev` | Disabled | Optional Gemini handoff and pipeline sync tooling (personal `everyday-voice` agent moved to standalone `bss-dev-pipeline`). |

Thin compatibility shims remain in `scripts/` during `v0.8.x` so legacy imports and CLI commands continue working until their planned removal in `v1.0.0`.
