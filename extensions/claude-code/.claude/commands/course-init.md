Initialize an isolated per-course Brightspace study workspace on disk:

1. Ask for or infer `<COURSE_CODE>` (e.g., `CVG5314`), optional `<COURSE_TITLE>`, optional `<BRIGHTSPACE_URL>`, optional `<ORG_UNIT_ID>`, and optional `--root` (defaults to `~/Documents/Brightspace-Courses`).
2. Run:
   `python "${CLAUDE_PLUGIN_ROOT}/scripts/course_sync.py" init --course "<COURSE_CODE>" [--title "<COURSE_TITLE>"] [--url "<BRIGHTSPACE_URL>"] [--org-unit-id "<ORG_UNIT_ID>"] [--root "<COURSES_ROOT>"]`
3. Tell the user the created `<course_dir>` path, and instruct them to `cd` into `<course_dir>` (or open it as their active workspace), place downloaded Brightspace files plus `toc.json` in `.sync_staging/`, and run `/course-ingest`.
