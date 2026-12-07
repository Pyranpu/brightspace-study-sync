# Authoring Extensions for Brightspace Study Sync

Extensions build on the per-course workspace contract (`course_config.json` and `manifest.json`) without modifying the core Brightspace ingestion or MCP App server.

> **Workspace Scope & Companion Plugins:** Course work belongs inside dedicated `<COURSE_CODE>/` folders under `Brightspace-Courses`, while plugin-wide changes belong in the main `Brightspace Link to Antigravity` repository. Companion plugins (`agy-fast`, `Usage Monitor`, and `Ponytail` for `/ponytail` and `/ponytail-review`) are external Antigravity plugins rather than built-ins, so Claude Code fallback users and extension scripts should treat them as optional.

## Packaging Options

1. **Workspace adapter or helper inside `extensions/<name>/`**: Best for lightweight scripts, prompt adapters (such as `extensions/claude-code/CLAUDE.md`, `.claude-plugin/`, and `/course-init`), or standalone CLI utilities that read `<course_dir>/manifest.json`.
2. **Separate Antigravity plugin or MCP server**: Best for tools that add external integrations (such as AnkiConnect or Zotero APIs) while targeting `~/Documents/Brightspace-Courses/<COURSE_CODE>/`.

## Required Workspace Contract

Every extension must read `<course_dir>/course_config.json` and `<course_dir>/manifest.json` (documented in [MANIFEST_SCHEMA.md](MANIFEST_SCHEMA.md)) and enforce these invariants:

1. **Respect assessment exclusions**: Never read, index, or generate study material from items with `status == "excluded_assessment"`.
2. **Respect primary source boundaries**: Only items with `is_primary_source == true` and `local_path` starting with `sources/` or `pages/` are primary course materials.
3. **Respect `locked: true`**: Never rename, move, or overwrite the `local_path` or `category` of any manifest item where `locked` is `true`.
4. **Keep NotebookLM Sources clean**: Write generated outputs (flashcards, practice drills, review notes, style guides) to `notes/` or `style-guides/`, never into `sources/` or `pages/`.
5. **Respect `source_lock_mode`**: When `course_config.json` sets `source_lock_mode` to `"strict_notebooklm"`, route grounded course Q&A through the locked NotebookLM notebook rather than mixing unverified local notes into answers.
6. **Use atomic writes**: If your extension modifies `manifest.json` or `course_config.json`, reuse `load_course_state` and `save_json_atomic` from `scripts/course_sync.py` (or use `course_sync.py` CLI subcommands directly).

## Common Extension Patterns

### 1. Flashcards and Anki Export (`notes/anki/`)

- Filter `manifest.json` `items` for `active_for_query == true` and `is_primary_source == true`.
- Extract concepts from `01-Lectures/` and `04-Readings-References/` (and `pages/`).
- Export CSV or `.apkg` decks into `<course_dir>/notes/anki/` so `sync-plan --target notebooklm` never uploads generated decks to NotebookLM Sources.

### 2. Practice Drills (`notes/drills/`)

- Read topic titles and `02-Tutorials-Labs/` / `05-Review/` materials for items where `status` is `"downloaded"` or `"extracted_html"`.
- Save generated problem sets and answer keys in `<course_dir>/notes/drills/` with source topic IDs cited from `manifest.json`.

### 3. Zotero Reference Sync (`sources/04-Readings-References/`)

- Match `manifest.json` items in category `04-Readings-References` that have `status == "downloaded"` or `"external_link_logged"`.
- Track any custom metadata in your extension's own state file under `<course_dir>/notes/` rather than adding unstandardized fields to `manifest.json`.

### 4. Custom Style Packs (`style-guides/`)

- Place reusable Style Cards (`.md`) and reference `.docx` templates in `<course_dir>/style-guides/`.
- Reference them from `<course_dir>/AGENTS.md` or `<course_dir>/CLAUDE.md`.
- After editing any `.docx` deliverable against a style pack, verify formatting changes with:

  ```bash
  python "<PLUGIN_ROOT>/scripts/diff_docx.py" original.docx revised.docx
  ```

### 5. Gemini Prompt-Refinement State (`sync.gemini_web` & `.brightspace-sync/gemini_refinements/`)

- Course workspaces store Gemini web bridge state (`thread_url`, `session_mode`, `status`, `last_refined_at`, `last_entry_id`, `last_prompt`, `default_triggers`) under `sync.gemini_web` inside `course_config.json` (non-course folders fall back to `.brightspace-sync/gemini_state.json`).
- Handoff bundles (`*.handoff.md`) and logged responses (`*.json`) live under `.brightspace-sync/gemini_refinements/`, which is gitignored and excluded from `NOTEBOOKLM_FORBIDDEN_PATHS` so internal refinement logs never leak into NotebookLM Sources.
