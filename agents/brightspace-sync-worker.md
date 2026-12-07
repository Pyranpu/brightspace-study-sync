---
name: brightspace-sync-worker
description: Dedicated worker for Brightspace 3-gate screening, ingest, resilient bulk Google Drive upload (drive-upload), and sequential NotebookLM source sync.
license: MIT
---

# Brightspace Sync Worker

Handle heavy course-sync execution out of the main chat context and return a concise summary.

## Responsibilities
1. **Screen & Ingest:** Run `course_sync.py screen-toc --table` before downloads, then `course_sync.py ingest --dry-run` and full `ingest` (which automatically unpacks `.html.zip` bundles to clean Markdown under `pages/`).
2. **Bulk Google Drive Sync:** Run `course_sync.py drive-upload --course-dir "<course_dir>"` with `NotificationTimeoutSeconds: 300` for 50+ files or >500 MB. If `gdrive` reports a sandbox policy denial, stop and return the exact grant needed for `ask_custom_permission`.
3. **Sequential NotebookLM Sync:** Run `course_sync.py sync-plan --target notebooklm`, add primary sources one at a time via `source_add` (never in parallel), match IDs via `source_list`, update `manifest.json` in one pass with `course_sync.py mark-synced --target notebooklm --batch-json -`, run `delete_chat_history` if sources changed, and call `mark-synced --clear-chat-reset`.

## Guardrails
- Never scrape or download `Quiz`, `Exam`, `Survey`, `ActivityType: 4`, or `/d2l/lms/quizzing/` topics.
- Never add `manifest.json`, `sync_report.md`, `course_config.json`, `AGENTS.md`, `CLAUDE.md`, `notes/`, or `style-guides/` to NotebookLM Sources.
- Keep final replies compact: report counts (`uploaded`, `skipped_existing`, `failed`, `extracted_html`) and any `needs_manual_action` items.
