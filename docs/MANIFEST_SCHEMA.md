# Manifest and CLI Schema (v1)

This document defines the v1 JSON schemas for `course_config.json` and `manifest.json`, the Source Lock invariant, and the `scripts/course_sync.py` CLI contract.

## 1. `course_config.json`

Stored at `<course_dir>/course_config.json`. Controls course metadata, source locking behavior, and opt-in cloud sync settings.

### Fields

| Field | Type | Description |
| :--- | :--- | :--- |
| `schema_version` | string | Schema version (`"1.0"`). |
| `course_code` | string | Normalized course identifier (for example `"COURSE101"`). |
| `course_title` | string | Human-readable course title. |
| `brightspace_url` | string | Course home URL on Brightspace. |
| `org_unit_id` | string | Brightspace numeric OrgUnit ID (as string, or empty string if unknown). |
| `source_lock_mode` | string | Legacy compatibility enum synced with `strictness_level`: `"local_only"`, `"local_and_notebooklm"`, `"strict_notebooklm"`. |
| `strictness_level` | string | Enum: `"level_1_open"`, `"level_2_research"`, `"level_3_locked"`. |
| `strictness_migrated_from` | string | Records original legacy `source_lock_mode` value captured during first migration. |
| `rubric_quotas` | object | Level 3 quotas: `min_base_papers`, `min_secondary_refereed`, `min_total_primary`. |
| `provenance_loss_confirmed` | boolean | Explicit confirmation flag required when leaving `level_3_locked`. |
| `custom_instructions_hash` | string | SHA-256 hex digest of generated `notebooklm_custom_instructions.txt`. |
| `custom_instructions_synced_at` | string or null | UTC ISO 8601 timestamp when instructions were pushed to NotebookLM (`null` when stale). |
| `custom_instructions_length_mode` | string | Configure Chat length mode: `"Default"`, `"Longer"`, or `"Shorter"`. |
| `sync.google_drive.enabled` | boolean | Opt-in flag for Google Drive sync (default `false`). |
| `sync.google_drive.folder_id` | string or null | Single target `<COURSE_CODE>` Google Drive folder ID. |
| `sync.google_drive.folder_name` | string | Target Google Drive folder name. |
| `sync.notebooklm.enabled` | boolean | Opt-in flag for NotebookLM sync (default `false`). |
| `sync.notebooklm.notebook_id` | string or null | NotebookLM notebook ID. |
| `sync.notebooklm.notebook_url` | string or null | NotebookLM notebook URL. |
| `sync.notebooklm.max_sources` | integer | Active source warning threshold (default `45`, up to `300` on Pro accounts). |
| `sync.notebooklm.last_usage` | object or null | Cached `get_usage` snapshot (`five_hour_used_pct`, `weekly_used_pct`, `resets_at`, `updated_at`). |
| `sync.notebooklm.sources_dirty_chat_reset_needed` | boolean | Set to `true` when active sources change while NotebookLM is enabled; reminds the user to clear stale NotebookLM chat history. |
| `sync.notion.enabled` | boolean | Opt-in flag for Master Notion Semester Hub sync (default `false`). |
| `sync.notion.course_page_id` | string or null | Notion page ID for this course inside the Master `Courses` database. |
| `sync.notion.course_page_url` | string | Notion page URL for this course inside the Master `Courses` database. |
| `sync.notion.last_synced_at` | string or null | UTC ISO 8601 timestamp of last Notion sync. |

### Example `course_config.json`

```json
{
  "schema_version": "1.0",
  "course_code": "COURSE101",
  "course_title": "Introduction to Engineering Design",
  "brightspace_url": "https://example.brightspace.com/d2l/home/12345",
  "org_unit_id": "12345",
  "source_lock_mode": "local_only",
  "sync": {
    "google_drive": {
      "enabled": false,
      "folder_id": null,
      "folder_name": "COURSE101"
    },
    "notebooklm": {
      "enabled": false,
      "notebook_id": null,
      "notebook_url": "",
      "sources_dirty_chat_reset_needed": false
    },
    "notion": {
      "enabled": false,
      "course_page_id": null,
      "course_page_url": "",
      "last_synced_at": null
    }
  }
}
```

---

## 2. `manifest.json`

Stored at `<course_dir>/manifest.json`. Tracks every discovered Brightspace topic under `items.<topic_id>`.

### Top-Level Fields

| Field | Type | Description |
| :--- | :--- | :--- |
| `schema_version` | string | Schema version (`"1.0"`). |
| `course_code` | string | Matching `course_code` from `course_config.json`. |
| `updated_at` | string (ISO 8601) | UTC timestamp of last manifest write. |
| `screen_summary` | object | Counts and pass flag recorded by the 3-gate screening pipeline (`screen1_excluded_assessments`, `screen1_videos_bookmarked`, `screen2_integrity_failures`, `screen3_unsorted_count`, `screen3_nlm_eligible_count`, `screen3_over_nlm_cap`, `passed_all_screens`). |
| `items` | object | Map of string `topic_id` to topic record object. |

### `items.<topic_id>` Fields

| Field | Type | Description |
| :--- | :--- | :--- |
| `topic_id` | string | Brightspace Topic ID (or deterministic fallback ID from DOM extraction). |
| `module_path` | string | Module hierarchy path joined by `" / "` (for example `"Module 1 / Week 1"`). |
| `title` | string | Topic title from Brightspace TOC. |
| `type_identifier` | string | Brightspace `TypeIdentifier` (for example `"File"`, `"Link"`, `"Quiz"`, `"Survey"`, `"Exam"`). |
| `status` | string | Enum: `"downloaded"`, `"extracted_html"`, `"external_link_logged"`, `"excluded_assessment"`, `"needs_manual_action"`. |
| `category` | string | Target category folder (`00-Course-Info`, `01-Lectures`, `02-Tutorials-Labs`, `03-Assignments-Projects`, `04-Readings-References`, `05-Review`, `99-Unsorted`, or `pages`). |
| `original_filename` | string | Original filename from Brightspace or download source. |
| `local_path` | string or null | Relative path inside `<course_dir>` using forward slashes (for example `"sources/01-Lectures/L01_Intro.pdf"`). |
| `source_url` | string | Original Brightspace or external URL. |
| `sha256` | string or null | Hex SHA-256 digest of the local file (computed for downloaded/extracted files). |
| `last_modified` | string or null | Last modified timestamp reported by Brightspace (if available). |
| `due_date` | string or null | Topic due date reported by Brightspace TOC (preserved for Notion and `DEADLINES.md`). |
| `synced_at` | string or null | UTC ISO 8601 timestamp when item was last ingested/updated. |
| `locked` | boolean | When `true`, `ingest` preserves the item's `local_path` and `category` instead of reclassifying or renaming it. |
| `active_for_query` | boolean | Whether the source is active in the Study Sources panel for querying/syncing. Always `false` for `excluded_assessment` and `needs_manual_action`. |
| `is_primary_source` | boolean | `true` only for primary course materials stored under `sources/` or `pages/`; always `false` for `excluded_assessment`. |
| `drive_file_id` | string or null | Google Drive file ID recorded by `mark-synced --target google_drive`. |
| `drive_synced_sha256` | string or null | `sha256` value at last Google Drive upload. |
| `notebooklm_synced_sha256` | string or null | `sha256` value at last NotebookLM upload. |
| `notebooklm_source_id` | string or null | Remote NotebookLM source ID recorded by `mark-synced --target notebooklm --remote-id <id>`. |
| `notion_page_id` | string or null | Remote Notion database row page ID recorded by `mark-synced --target notion --remote-id <id>`. |
| `notion_synced_sha256` | string or null | Content/metadata fingerprint recorded at last Notion sync to keep re-syncs idempotent. |
| `notes` | string | Diagnostic note (for example assessment exclusion reason or manual action details). |

### Status Enum Semantics

- `downloaded`: Binary or document file matched in `--downloads-dir`, classified, renamed, and stored under `sources/<category>/`.
- `extracted_html`: Brightspace HTML topic converted to Markdown with YAML frontmatter under `pages/<module_slug>/<topic_slug>.md`.
- `external_link_logged`: External link logged as a Markdown stub under `pages/links/<slug>.md`.
- `excluded_assessment`: Topic matched `TypeIdentifier` in `{"Quiz", "Survey", "Exam"}` (case-insensitive) or URL matching `/d2l/lms/quizzing/`. Skipped from download, `active_for_query: false`, `is_primary_source: false`.
- `needs_manual_action`: File missing, DRM-protected, or LTI tool requiring manual review (`active_for_query: false`).

---

## 3. Source Lock Invariant (`is_securely_locked`)

`compute_lock_status(course_dir)` in `scripts/course_sync.py` evaluates `is_securely_locked`. It returns `true` **only** when every condition below holds:

1. `course_config.json` has `source_lock_mode == "strict_notebooklm"`.
2. `sync.notebooklm.enabled == true`.
3. `sync.notebooklm.notebook_url` is non-empty.
4. `active_count > 0` (at least one manifest item has `active_for_query == true`).
5. Every item with `active_for_query == true` has `is_primary_source == true`, a safe `local_path` starting with `"sources/"` or `"pages/"` (no `..` segments), and an extension in `NOTEBOOKLM_ALLOWED_EXTENSIONS`.

If any condition fails, `is_securely_locked` is `false` and `violations` lists the specific reasons.

### NotebookLM Source Isolation Rule

`sync-plan --target notebooklm` outputs **only** manifest items where:
- `active_for_query == true`
- `is_primary_source == true`
- `local_path` starts with `sources/` or `pages/`
- File extension is in `{".pdf", ".md", ".txt", ".docx", ".pptx", ".mp3", ".m4a", ".jpg", ".png"}`
- `notebooklm_synced_sha256 != sha256`

Metadata and control files (`manifest.json`, `sync_report.md`, `course_config.json`, `AGENTS.md`, `CLAUDE.md`, `style-guides/`, `notebooklm_custom_instructions.txt`) are **never** emitted as NotebookLM Sources. Project instructions go into `notebooklm_custom_instructions.txt` (strictly capped at 10,000 characters) for **Configure Chat > Custom**.

---

## 4. `scripts/course_sync.py` CLI Contract

All commands use Python 3 standard library only.

### `init`

Scaffolds `<root>/<COURSE_CODE>/` (default root: `~/Downloads`, or your saved `courses_root` in `profile.json`) with `sources/00-Course-Info/` through `sources/99-Unsorted/`, `pages/`, `pages/links/`, `notes/`, `style-guides/`, `course_config.json`, `manifest.json`, `AGENTS.md`, `CLAUDE.md`, `.claude/commands/*.md` (including `course-init.md`), `.claude/agents/*.md`, and `.gitignore`.

```bash
python scripts/course_sync.py init \
  --course <CODE> \
  [--title "..."] \
  [--url "..."] \
  [--org-unit-id "..."] \
  [--root <path>]
```

### `ingest`

Parses raw D2L LE TOC JSON (`{"Modules": [...]}`) or normalized DOM-fallback JSON, excludes assessments, converts HTML topics (and `.html.zip` / `.htm.zip` bundles unless `--keep-raw-html-zips` is passed) to Markdown, classifies and renames downloaded files, updates `manifest.json` atomically, and writes `sync_report.md`.

```bash
python scripts/course_sync.py ingest \
  --course-dir <dir> \
  --toc <toc.json> \
  [--downloads-dir <dir>] \
  [--html-dir <dir>] \
  [--include-videos] \
  [--keep-raw-html-zips] \
  [--dry-run]
```

Category prefixes used by deterministic renaming:

| Category Folder | Filename Prefix |
| :--- | :--- |
| `00-Course-Info` | `INFO` |
| `01-Lectures` | `L` |
| `02-Tutorials-Labs` | `T` |
| `03-Assignments-Projects` | `A` |
| `04-Readings-References` | `R` |
| `05-Review` | `REV` |
| `99-Unsorted` | `U` |

### `sync-plan`

Outputs a JSON object `{"target": ..., "course_code": ..., "count": ..., "items": [...]}` of pending items for the requested target. When `target` is `"google_drive"`, includes `single_folder: true`, `folder_id`, and per-item collision-free `drive_upload_name` (`P_<module>_<file>.md` for `pages/`). When `target` is `"notebooklm"`, includes `remove_count`, `to_remove`, per-item `drive_url`, `total_eligible_active`, `recommended_max_sources`, and `over_source_cap`, and writes `<course_dir>/notebooklm_custom_instructions.txt` (<= 10,000 characters). If `sync.<target>.enabled` is `false`, prints an opt-in message and exits with status code `2`.

```bash
python scripts/course_sync.py sync-plan \
  --course-dir <dir> \
  --target <google_drive|notebooklm>
```

### `record-nlm-usage`

Saves a cached `get_usage` snapshot (`five_hour_used_pct`, `weekly_used_pct`, `resets_at`) into `course_config.json` (and optionally sibling course workspaces via `--all-courses`) so the Study Sources panel displays current NotebookLM quota headroom.

```bash
python scripts/course_sync.py record-nlm-usage \
  --course-dir <dir> \
  --five-hour <pct> \
  --weekly <pct> \
  [--resets-at <iso>] \
  [--all-courses]
```

### `mark-synced`

Updates `drive_synced_sha256` (`drive_file_id`), `notebooklm_synced_sha256` (`notebooklm_source_id`), or `notion_synced_sha256` (`notion_page_id`) for a single `--topic-id` or a batch `--batch-json` list (`[{"topic_id", "remote_id", "removed"}]` or `-` for stdin), persists `sync.notion.course_page_id` / `course_page_url` when passed for `--target notion`, clears sync fields on `--removed`, or resets `sources_dirty_chat_reset_needed` with `--clear-chat-reset`.

```bash
python scripts/course_sync.py mark-synced \
  --course-dir <dir> \
  --target <google_drive|notebooklm|notion> \
  [--topic-id <id>] \
  [--remote-id <id>] \
  [--batch-json <path|->] \
  [--course-page-id <id>] \
  [--course-page-url <url>] \
  [--removed] \
  [--clear-chat-reset]
```

### `notion-plan`

Aggregates one course (`--course-dir`) or every synced course under `--courses-root` into a single JSON payload (`profile_notion`, `courses`, `modules`, `assessments`, `pending_assessment_count`) for `/notion-hub` Master Semester Hub sync.

```bash
python scripts/course_sync.py notion-plan \
  [--course-dir <dir>] \
  [--courses-root <root>] \
  [--include-synced]
```

### `drive-upload`

Uploads pending primary files from `manifest.json` into the single `<COURSE_CODE>` Google Drive folder using `gdrive readonly ls <folder_id> --max 0 --json` to skip already-uploaded filenames, retries HTTP `403`/`429` rate limits (`5s, 15s, 30s` by default), stops cleanly on sandbox policy denials, and saves `manifest.json` atomically even on partial runs.

```bash
python scripts/course_sync.py drive-upload \
  --course-dir <dir> \
  [--folder-id <id>] \
  [--dry-run] \
  [--max-retries 3] \
  [--retry-delays 5,15,30]
```

### `report`

Regenerates `<course_dir>/sync_report.md` from the current `manifest.json`.

```bash
python scripts/course_sync.py report --course-dir <dir>
```

### `screen-toc` (Screen 1 Pre-Download Gate)

Audits `toc.json` before browser downloads start, counting eligible documents, cached skips, bookmarked raw videos (`--include-videos` overrides), external links, and excluded assessments.

```bash
python scripts/course_sync.py screen-toc \
  --course-dir <dir> \
  --toc <toc.json> \
  [--include-videos] \
  [--table]
```

### `bundle-nlm` & `export-deadlines`

- `bundle-nlm --course-dir <dir> [--max-sources 45]` merges extracted Markdown pages by module under `pages/_bundled/` and toggles individual micro-pages inactive so NotebookLM stays under its 50-source cap.
- `export-deadlines --course-dir <dir> [--toc <toc.json>] [--events <events.json>]` writes `DEADLINES.md` (including TOC-only quiz/exam titles tagged `[Assessment]` without downloading them) and `course.ics`.

### `profile-init` & `profile-show`

Manage `~/.brightspace-study-sync/profile.json` outside any course or git repo so `init` inherits each student's root Google Drive study folder (`drive_folder_id`, `drive_folder_name`), local `courses_root`, study style, Master Notion Hub IDs/theme (`notion_hub_page_id`, `notion_courses_ds_id`, `notion_modules_ds_id`, `notion_deadlines_ds_id`, `notion_theme`, `notion_term`), and default opt-in sync settings.

---

## 5. Shared Python API (`scripts/course_sync.py`)

Used directly by `scripts/study_panel_mcp.py` and available to Python extensions:

- `is_primary_local_path(local_path: Any) -> bool`
- `validate_downloaded_file(path: Path) -> tuple[bool, str]`
- `screen_toc(course_dir: Path, toc_data: Any, include_videos: bool = False) -> dict`
- `load_course_state(course_dir: Path) -> tuple[dict, dict]`
- `save_json_atomic(path: Path, data: dict) -> None`
- `build_custom_instructions(course_dir: Path, max_chars: int = 10000) -> str`
- `compute_lock_status(course_dir: Path) -> dict`
