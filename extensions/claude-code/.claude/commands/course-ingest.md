Ingest new Brightspace downloads into the current course workspace using the 3-gate screening pipeline:

1. Locate `toc.json` plus any downloads/HTML folders (ask the user for paths if `.sync_staging` is empty).
2. Run Screen 1 audit:
   `python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py screen-toc --course-dir . --toc <toc.json> --table`
3. Run ingest (automatically validates PDF/Office integrity, updates `COURSE_INDEX.md`, `notes/summaries/`, `DEADLINES.md`, and `course.ics`):
   `python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py ingest --course-dir . --toc <toc.json> [--downloads-dir <dir>] [--html-dir <dir>]`
4. Print the updated `sync_report.md` summary and highlight any `needs_manual_action` or `99-Unsorted` items.
