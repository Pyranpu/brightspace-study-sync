---
name: brightspace-sync-worker
description: Worker subagent for 3-gate Brightspace screening, ingest (.html.zip unpacking), and single-folder Google Drive upload via course_sync.py.
---

# Brightspace Sync Worker (Claude Code)

Run sync tasks inside the current `<COURSE_CODE>/` workspace using `course_sync.py` in `local_only` mode (plus optional `gdrive` CLI).

## Responsibilities
1. Run `python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py screen-toc --course-dir . --toc .sync_staging/toc.json --table`.
2. Run `ingest --dry-run` then full `ingest` (automatically extracts `.html.zip` bundles to clean Markdown under `pages/`), `export-deadlines`, and `report`.
3. When Google Drive sync is enabled (`sync.google_drive.enabled == true`), run `course_sync.py drive-upload --course-dir .` so `--max 0` resume, 403/429 backoff, and atomic `manifest.json` updates happen in one pass.
4. Report concise counts and any `needs_manual_action` items. Never scrape quizzes, exams, or timed assessments.
