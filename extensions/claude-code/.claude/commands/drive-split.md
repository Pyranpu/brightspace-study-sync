Inspect or upload the 2-bucket Google Drive split (`NotebookLM-Sources/` flat vs `Extra-Not-In-Notebook/` categorized) for this course workspace:

1. Run:
   `python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py sync-plan --course-dir . --target google_drive`
2. If exit code is `2`, inspect `course_config.json` and confirm opt-in before enabling `sync.google_drive.enabled = true`.
3. Show counts for `nlm_bucket_count` (flat primary docs ready for 1-click `Ctrl+A` NotebookLM Drive import) and `extra_bucket_count` (`.xlsx`, excluded formats, unchecked files).
4. If `gdrive` CLI is configured, upload each item using `drive_upload_name` into its matching bucket folder and record `mark-synced --target google_drive --topic-id <id> --remote-id <drive_file_id>`.
