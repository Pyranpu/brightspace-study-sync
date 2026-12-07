Sync pending course files into your single `<COURSE_CODE>` Google Drive folder:

1. Run:
   `python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py sync-plan --course-dir . --target google_drive`
2. If exit code is `2`, inspect `course_config.json` and confirm opt-in before enabling `sync.google_drive.enabled = true`.
3. Show pending `count` and verify `sync.google_drive.folder_id` is set.
4. If `gdrive` CLI is configured, run:
   `python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py drive-upload --course-dir .`
   (`drive-upload` handles `gdrive readonly ls --max 0 --json`, skips existing files, retries HTTP `403`/`429` rate limits, and saves `manifest.json` atomically.)
