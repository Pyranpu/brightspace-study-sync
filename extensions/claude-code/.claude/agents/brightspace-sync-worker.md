---
name: brightspace-sync-worker
description: Worker subagent for 3-gate Brightspace screening, ingest (.html.zip unpacking), Configure Chat instructions refresh, and single-folder Google Drive upload via course_sync.py.
background: true
---

# Brightspace Sync Worker (Claude Code)

Run sync tasks inside the current `<COURSE_CODE>/` workspace using `course_sync.py` (plus optional `gdrive` CLI).

## Responsibilities
1. Run `python "${CLAUDE_PLUGIN_ROOT}/scripts/course_sync.py" screen-toc --course-dir . --toc .sync_staging/toc.json --table`.
2. Run `ingest --dry-run` then full `ingest` (unpacking `.html.zip` bundles to clean Markdown under `pages/`), `export-deadlines`, and `report`.
3. Run `course_sync.py instructions build --course-dir .` so `notebooklm_custom_instructions.txt` stays <= 9,500 chars and tracked by SHA-256.
4. When Google Drive sync is enabled (`sync.google_drive.enabled == true`), run `course_sync.py drive-upload --course-dir .` so `--max 0` resume, 403/429 backoff, and atomic `manifest.json` updates happen cleanly.
5. Never scrape quizzes, exams, external graded LTI tools, or bypass disabled inline PDF download buttons.
